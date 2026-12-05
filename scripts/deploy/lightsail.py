"""Deploy do Baliza no AWS Lightsail Containers (HTTPS público, serve front + API + MCP).

Uso: python scripts/deploy/lightsail.py [--sem-build]
Lê credenciais e variáveis do .env (nunca imprime segredos). Fluxo: docker build → push no ECR →
serviço Lightsail (cria se não existir, com acesso ao ECR privado) → nova implantação → espera ACTIVE.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

import boto3
from dotenv import dotenv_values, load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
SERVICO, REPO, POTENCIA = "baliza", "baliza", "medium"
# variáveis repassadas ao container (as de AWS são necessárias para Bedrock/Textract/S3: não há role no Lightsail)
PREFIXOS = ("BALIZA_", "NEO4J_", "AWS_", "BASALTO_", "BEDROCK_", "MCP_", "S3_")


def sh(*cmd: str, entrada: str | None = None) -> None:
    subprocess.run(cmd, check=True, input=entrada, text=True, cwd=RAIZ)


def main() -> None:
    load_dotenv(RAIZ / ".env")
    env = {k: (v or "").split(" #")[0].strip() for k, v in dotenv_values(RAIZ / ".env").items()}
    env = {k: v for k, v in env.items() if k.startswith(PREFIXOS) and v}
    s = boto3.Session()
    conta = s.client("sts").get_caller_identity()["Account"]
    regiao = s.region_name or "us-east-1"
    ecr, ls = s.client("ecr"), s.client("lightsail")
    uri = f"{conta}.dkr.ecr.{regiao}.amazonaws.com/{REPO}"
    tag = time.strftime("%Y%m%d-%H%M%S")

    if "--sem-build" not in sys.argv:
        sh("docker", "build", "-t", "baliza", ".")
    tok = ecr.get_authorization_token()["authorizationData"][0]
    usuario, senha = base64.b64decode(tok["authorizationToken"]).decode().split(":", 1)
    sh("docker", "login", "-u", usuario, "--password-stdin", tok["proxyEndpoint"], entrada=senha)
    sh("docker", "tag", "baliza", f"{uri}:{tag}")
    sh("docker", "push", "-q", f"{uri}:{tag}")

    try:
        svc = ls.get_container_services(serviceName=SERVICO)["containerServices"][0]
    except ls.exceptions.NotFoundException:
        svc = ls.create_container_service(
            serviceName=SERVICO, power=POTENCIA, scale=1,
            privateRegistryAccess={"ecrImagePullerRole": {"isActive": True}},
        )["containerService"]
        print("serviço criado; aguardando ficar pronto…")
    while svc["state"] in ("PENDING", "DEPLOYING", "UPDATING"):
        time.sleep(10)
        svc = ls.get_container_services(serviceName=SERVICO)["containerServices"][0]

    papel = svc["privateRegistryAccess"]["ecrImagePullerRole"].get("principalArn")
    if papel:
        ecr.set_repository_policy(repositoryName=REPO, policyText=json.dumps({
            "Version": "2008-10-17",
            "Statement": [{"Sid": "lightsail-pull", "Effect": "Allow", "Principal": {"AWS": papel},
                           "Action": ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]}],
        }))

    ls.create_container_service_deployment(
        serviceName=SERVICO,
        containers={"app": {"image": f"{uri}:{tag}", "environment": env, "ports": {"8000": "HTTP"}}},
        publicEndpoint={"containerName": "app", "containerPort": 8000,
                        "healthCheck": {"path": "/api/saude", "intervalSeconds": 10, "timeoutSeconds": 5,
                                        "healthyThreshold": 2, "unhealthyThreshold": 5, "successCodes": "200"}},
    )
    print(f"implantando {tag}…")
    while True:
        time.sleep(15)
        svc = ls.get_container_services(serviceName=SERVICO)["containerServices"][0]
        dep = svc.get("currentDeployment", {})
        imagem = dep.get("containers", {}).get("app", {}).get("image", "")
        if dep.get("state") == "ACTIVE" and imagem.endswith(tag):
            break
        nxt = svc.get("nextDeployment", {}).get("state")
        if nxt == "FAILED" or dep.get("state") == "FAILED":
            sys.exit("implantação falhou: veja os logs com get_container_log")
        print(" ", svc["state"], nxt or dep.get("state"))
    print("no ar:", svc["url"], "| MCP:", svc["url"].rstrip("/") + "/mcp/?k=demo-ana")


if __name__ == "__main__":
    main()
