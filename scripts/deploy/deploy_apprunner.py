"""Deploy idempotente do Baliza (FastAPI + MCP) no AWS App Runner.

Uso (na raiz do repo, com .env preenchido):
    .venv/bin/python scripts/deploy/deploy_apprunner.py            # build + push + cria/atualiza
    .venv/bin/python scripts/deploy/deploy_apprunner.py --sem-build # só atualiza o serviço

Passos: docker build (linux/amd64) -> ECR `baliza` -> roles IAM -> App Runner `baliza-api`
(1 vCPU / 2 GB, porta 8000, health check /api/saude). Nunca imprime segredos.

Credenciais AWS dentro do container: tenta uma instance role (tasks.apprunner.amazonaws.com).
Se o IAM negar, cai para AWS_ACCESS_KEY_ID/SECRET/SESSION_TOKEN do .env como variáveis de
ambiente do serviço. Credenciais temporárias de workshop expiram: rode o script de novo para renovar.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parents[2]
REPO_ECR = "baliza"
SERVICO = "baliza-api"
ROLE_ECR = "AppRunnerECRAccessRole"
ROLE_INSTANCIA = "BalizaAppRunnerInstanceRole"

VARS_APP = [
    "NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE",
    "AWS_REGION", "BALIZA_S3_BUCKET", "BASALTO_URL", "BASALTO_TOKEN",
    "BALIZA_MCP_TOKENS", "BALIZA_BEDROCK_MODEL", "BALIZA_CONFIANCA_MIN", "DATAJUD_API_KEY",
]
VARS_CRED = ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"]


def log(msg: str) -> None:
    print(f"[deploy] {msg}", flush=True)


def carregar_env() -> dict[str, str]:
    env = {k: (v or "").split(" #")[0].strip() for k, v in dotenv_values(os.environ.get("BALIZA_ENV_FILE", RAIZ / ".env")).items()}
    return {k: v for k, v in env.items() if v}


def sessao(env: dict[str, str]) -> boto3.Session:
    return boto3.Session(
        aws_access_key_id=env.get("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=env.get("AWS_SECRET_ACCESS_KEY"),
        aws_session_token=env.get("AWS_SESSION_TOKEN"),
        region_name=env.get("AWS_REGION", "us-east-1"),
    )


def sh(*cmd: str, entrada: str | None = None) -> None:
    subprocess.run(cmd, check=True, input=entrada, text=True, cwd=RAIZ)


def build_push(s: boto3.Session, tag: str) -> str:
    ecr = s.client("ecr")
    try:
        uri = ecr.create_repository(repositoryName=REPO_ECR)["repository"]["repositoryUri"]
        log(f"repo ECR criado: {uri}")
    except ecr.exceptions.RepositoryAlreadyExistsException:
        uri = ecr.describe_repositories(repositoryNames=[REPO_ECR])["repositories"][0]["repositoryUri"]
    auth = ecr.get_authorization_token()["authorizationData"][0]
    usuario, senha = base64.b64decode(auth["authorizationToken"]).decode().split(":", 1)
    sh("docker", "login", "-u", usuario, "--password-stdin", auth["proxyEndpoint"], entrada=senha)
    imagem = f"{uri}:{tag}"
    sh("docker", "build", "--platform", "linux/amd64", "-t", imagem, "-t", f"{uri}:latest", ".")
    sh("docker", "push", imagem)
    sh("docker", "push", f"{uri}:latest")
    return imagem


def garantir_role(iam, nome: str, principal: str, politicas: list[str], inline: dict | None = None) -> str | None:
    confianca = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": principal}, "Action": "sts:AssumeRole"}]}
    try:
        try:
            arn = iam.get_role(RoleName=nome)["Role"]["Arn"]
        except iam.exceptions.NoSuchEntityException:
            arn = iam.create_role(RoleName=nome, AssumeRolePolicyDocument=json.dumps(confianca))["Role"]["Arn"]
            log(f"role criada: {nome}")
            time.sleep(10)  # propagação do IAM
        for p in politicas:
            iam.attach_role_policy(RoleName=nome, PolicyArn=p)
        if inline:
            iam.put_role_policy(RoleName=nome, PolicyName=f"{nome}-inline", PolicyDocument=json.dumps(inline))
        return arn
    except ClientError as e:
        log(f"IAM negado para {nome}: {e.response['Error']['Code']}")
        return None


POLITICA_APP = {
    "Version": "2012-10-17",
    "Statement": [
        {"Effect": "Allow", "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream", "bedrock:Converse", "bedrock:ConverseStream"], "Resource": "*"},
        {"Effect": "Allow", "Action": ["textract:*"], "Resource": "*"},
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"], "Resource": "*"},
    ],
}


def implantar(s: boto3.Session, env: dict[str, str], imagem: str) -> str:
    iam = s.client("iam")
    arn_ecr = garantir_role(iam, ROLE_ECR, "build.apprunner.amazonaws.com",
                            ["arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"])
    if not arn_ecr:
        sys.exit("Sem role de acesso ao ECR o App Runner não puxa a imagem. Use o fallback (cloudflared), ver docs/demo-mcp.md.")
    arn_inst = garantir_role(iam, ROLE_INSTANCIA, "tasks.apprunner.amazonaws.com", [], POLITICA_APP)

    vars_rt = {k: env[k] for k in VARS_APP if k in env}
    vars_rt["BALIZA_BACKEND"] = "neo4j"
    vars_rt.setdefault("AWS_REGION", "us-east-1")
    if not arn_inst:
        log("sem instance role: passando credenciais temporárias como env (expiram!)")
        vars_rt.update({k: env[k] for k in VARS_CRED if k in env})

    origem = {
        "ImageRepository": {
            "ImageIdentifier": imagem,
            "ImageRepositoryType": "ECR",
            "ImageConfiguration": {"Port": "8000", "RuntimeEnvironmentVariables": vars_rt},
        },
        "AutoDeploymentsEnabled": False,
        "AuthenticationConfiguration": {"AccessRoleArn": arn_ecr},
    }
    instancia = {"Cpu": "1024", "Memory": "2048"}
    if arn_inst:
        instancia["InstanceRoleArn"] = arn_inst
    saude = {"Protocol": "HTTP", "Path": "/api/saude", "Interval": 10, "Timeout": 5, "HealthyThreshold": 1, "UnhealthyThreshold": 5}

    ar = s.client("apprunner")
    existente = next((x for x in ar.list_services()["ServiceSummaryList"] if x["ServiceName"] == SERVICO), None)
    if existente:
        arn = existente["ServiceArn"]
        esperar(ar, arn, aceitar_falha=True)
        ar.update_service(ServiceArn=arn, SourceConfiguration=origem, InstanceConfiguration=instancia, HealthCheckConfiguration=saude)
        log("serviço atualizado")
    else:
        for tentativa in range(6):  # role recém-criada pode demorar a propagar
            try:
                arn = ar.create_service(ServiceName=SERVICO, SourceConfiguration=origem,
                                        InstanceConfiguration=instancia, HealthCheckConfiguration=saude)["Service"]["ServiceArn"]
                break
            except ClientError as e:
                if e.response["Error"]["Code"] == "AccessDeniedException":
                    sys.exit(f"App Runner negado nesta conta ({e.response['Error']['Message'][:160]}...). "
                             "Imagem já está no ECR; use o fallback cloudflared (docs/demo-mcp.md).")
                if tentativa == 5 or "role" not in str(e).lower():
                    raise
                time.sleep(10)
        log("serviço criado")
    time.sleep(5)
    svc = esperar(ar, arn)
    return "https://" + svc["ServiceUrl"]


def esperar(ar, arn: str, aceitar_falha: bool = False) -> dict:
    while True:
        svc = ar.describe_service(ServiceArn=arn)["Service"]
        st = svc["Status"]
        if st == "RUNNING":
            return svc
        if st.endswith("FAILED") or st in ("DELETED", "PAUSED"):
            if aceitar_falha:
                return svc
            sys.exit(f"serviço em estado {st}; veja os logs no console do App Runner")
        log(f"status: {st}…")
        time.sleep(15)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-build", action="store_true", help="não rebuilda; usa :latest do ECR")
    a = ap.parse_args()
    env = carregar_env()
    s = sessao(env)
    tag = time.strftime("%Y%m%d-%H%M%S")
    if a.sem_build:
        uri = s.client("ecr").describe_repositories(repositoryNames=[REPO_ECR])["repositories"][0]["repositoryUri"]
        imagem = f"{uri}:latest"
    else:
        imagem = build_push(s, tag)
    url = implantar(s, env, imagem)
    log(f"no ar: {url}")
    log(f"MCP:   {url}/mcp/?k=demo-ana")


if __name__ == "__main__":
    main()
