// Nova análise (/app/nova): Perfil → Envio → Leitura ao vivo → Resultado, na mesma rota.
// Spec: docs/ux/baliza-ux.json telas "entrada", "envio" e "processamento".
import { useEffect, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { AnimatePresence, LayoutGroup, motion, useReducedMotion } from 'motion/react'
import { EASE, mola, suave, surgir } from '../../lib/motion'
import { api } from '../../lib/api'
import { arquivoExemplo } from './exemplo'
import Leitura from './Leitura'
import { PERFIL_ROTULO, Seta, type Perfil } from './comum'
import './nova.css'

type Passo = 'perfil' | 'envio' | 'leitura'

const PERFIS: { valor: Perfil; rotulo: string; apoio: string }[] = [
  { valor: 'aquisicao', rotulo: 'Auditoria de aquisição', apoio: 'Carteira da empresa-alvo, antes da assinatura do contrato de compra.' },
  { valor: 'migracao', rotulo: 'Migração de carteira', apoio: 'Carteira de contencioso que o escritório vai receber.' },
]

const EXTENSOES = ['.xlsx', '.xls', '.csv', '.zip', '.pdf']
const TRILHO: { id: string; rotulo: string }[] = [
  { id: 'perfil', rotulo: 'Perfil' }, { id: 'envio', rotulo: 'Envio' }, { id: 'leitura', rotulo: 'Leitura' }, { id: 'resultado', rotulo: 'Resultado' },
]

export const fmtTamanho = (b: number) =>
  b < 1024 ? `${b} B` : b < 1024 ** 2 ? `${(b / 1024).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} KB` : `${(b / 1024 ** 2).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB`
const extensao = (n: string) => (n.includes('.') ? n.slice(n.lastIndexOf('.')).toLowerCase() : '')

// ------------------------------------------------------------------ ícones (traço 1.5, cor herdada)
const Ic = ({ children, t = 26 }: { children: ReactNode; t?: number }) => (
  <svg width={t} height={t} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="square" aria-hidden>{children}</svg>
)
const IcDeal = () => <Ic><path d="M3 7h7v12H3zM14 5h7v14h-7z" /><path d="M6.5 11h0M17.5 9v6M10 13h4" /></Ic>
const IcMigracao = () => <Ic><path d="M3 8h14l-3.5-3.5M21 16H7l3.5 3.5" /></Ic>
const IcArquivo = () => <Ic t={34}><path d="M6 3h9l4 4v14H6z" /><path d="M15 3v4h4M12 17v-6M9.5 13.5 12 11l2.5 2.5" /></Ic>
const IcCadeado = () => <Ic t={16}><path d="M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3" /></Ic>

// ------------------------------------------------------------------ trilho de passos (topo)
function TrilhoPassos({ atual }: { atual: string }) {
  const iAtual = TRILHO.findIndex(t => t.id === atual)
  return (
    <ol style={{ display: 'flex', gap: 0, listStyle: 'none', margin: 0, padding: 0 }} aria-label="Etapas da nova análise">
      {TRILHO.map((t, i) => {
        const feito = i < iAtual, ativo = i === iAtual
        return (
          <li key={t.id} style={{ display: 'flex', alignItems: 'center' }} aria-current={ativo ? 'step' : undefined}>
            <span style={{ position: 'relative', display: 'inline-flex', alignItems: 'center', gap: 10, padding: '10px 4px' }}>
              <span className="mono" style={{ fontSize: 11, color: ativo ? 'var(--champ)' : feito ? 'var(--gelo-2)' : 'var(--gelo-3)', transition: 'color var(--t-base) var(--ease)' }}>
                {String(i + 1).padStart(2, '0')}
              </span>
              <span style={{ fontSize: 13.5, color: ativo ? 'var(--porc)' : feito ? 'var(--gelo-2)' : 'var(--gelo-3)', transition: 'color var(--t-base) var(--ease)' }}>{t.rotulo}</span>
              {ativo && <motion.span layoutId="nv-passo" transition={mola} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 1.5, background: 'var(--champ)' }} />}
            </span>
            {i < TRILHO.length - 1 && (
              <span style={{ width: 44, height: 1, margin: '0 14px', background: 'var(--linhaE)', position: 'relative', overflow: 'hidden' }}>
                <motion.span initial={false} animate={{ scaleX: feito ? 1 : 0 }} transition={suave('lento')}
                  style={{ position: 'absolute', inset: 0, background: 'var(--gelo-2)', transformOrigin: 'left' }} />
              </span>
            )}
          </li>
        )
      })}
    </ol>
  )
}

// ------------------------------------------------------------------ arcos de fundo (moldura)
function Arcos() {
  const reduz = useReducedMotion()
  return (
    <svg className="nv-arcos" viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" aria-hidden>
      {[260, 380, 500, 620].map((r, i) => (
        <motion.circle key={r} cx="1080" cy="820" r={r} fill="none" stroke="rgba(216,200,214,.10)" strokeWidth="1"
          initial={reduz ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.24, ease: EASE, delay: 0.1 + i * 0.08 }} />
      ))}
    </svg>
  )
}

// ------------------------------------------------------------------ passo 1: perfil
function PassoPerfil({ perfil, setPerfil, nome, setNome, seguir }: {
  perfil: Perfil | null; setPerfil: (p: Perfil) => void; nome: string; setNome: (s: string) => void; seguir: () => void
}) {
  const pronto = !!perfil && nome.trim().length > 0
  return (
    <motion.div variants={{ visivel: { transition: { staggerChildren: 0.05 } } }} initial="oculto" animate="visivel">
      <motion.p variants={surgir} className="eyebrow" style={{ color: 'var(--ameixa)', margin: 0 }}>01 · Perfil da análise</motion.p>
      <motion.h1 variants={surgir} className="serif" style={{ fontSize: 'clamp(40px, 5vw, 60px)', lineHeight: 1.02, margin: '18px 0 12px', letterSpacing: '-.01em', color: 'var(--tinta)' }}>
        Qual carteira <em style={{ color: 'var(--vinho)' }}>vamos ler?</em>
      </motion.h1>
      <motion.p variants={surgir} style={{ fontSize: 15.5, lineHeight: 1.6, color: 'var(--tinta-2)', margin: '0 0 36px', maxWidth: 520 }}>
        O perfil muda o que a Baliza destaca na leitura. A avaliação do advogado anterior, se vier, é mantida exatamente como está.
      </motion.p>

      <LayoutGroup id="perfis">
        <motion.div variants={surgir} className="nv-perfis" role="radiogroup" aria-label="Perfil da análise"
          style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 40 }}>
          {PERFIS.map(p => {
            const sel = perfil === p.valor
            return (
              <button key={p.valor} type="button" role="radio" aria-checked={sel} className="nv-perfil" onClick={() => setPerfil(p.valor)}
                style={{ borderColor: sel ? 'var(--vinho)' : undefined }}>
                {sel && <motion.span layoutId="nv-perfil-sel" transition={mola} aria-hidden
                  style={{ position: 'absolute', inset: -1, border: '1.5px solid var(--vinho)', background: 'var(--champ-fill)', pointerEvents: 'none' }} />}
                <span style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', color: 'var(--vinho)' }}>
                  {p.valor === 'aquisicao' ? <IcDeal /> : <IcMigracao />}
                  <span aria-hidden style={{ width: 18, height: 18, borderRadius: '50%', border: `1.5px solid ${sel ? 'var(--vinho)' : 'var(--linha)'}`, display: 'grid', placeItems: 'center', transition: 'border-color var(--t-rapido) var(--ease)' }}>
                    <AnimatePresence>{sel && <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} exit={{ scale: 0 }} transition={suave('rapido')}
                      style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--vinho)' }} />}</AnimatePresence>
                  </span>
                </span>
                <span style={{ fontSize: 17, fontWeight: 600, color: 'var(--tinta)', position: 'relative' }}>{p.rotulo}</span>
                <span style={{ fontSize: 13.5, lineHeight: 1.5, color: 'var(--ameixa)', position: 'relative' }}>{p.apoio}</span>
              </button>
            )
          })}
        </motion.div>
      </LayoutGroup>

      <motion.label variants={surgir} style={{ display: 'block' }}>
        <span className="eyebrow" style={{ color: 'var(--ameixa)' }}>Nome da carteira</span>
        <input className="nv-campo" value={nome} onChange={e => setNome(e.target.value)} placeholder="Carteira Alfa Distribuidora"
          onKeyDown={e => { if (e.key === 'Enter' && pronto) seguir() }} maxLength={80} />
      </motion.label>

      <motion.div variants={surgir} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 40, gap: 16 }}>
        <span style={{ fontSize: 12.5, color: 'var(--tinta-3)' }}>{pronto ? 'Tudo certo para seguir.' : !perfil ? 'Escolha o perfil da análise.' : 'Dê um nome à carteira.'}</span>
        <button className="nv-btn nv-primario" disabled={!pronto} onClick={seguir}>Continuar <Seta /></button>
      </motion.div>
    </motion.div>
  )
}

// ------------------------------------------------------------------ passo 2: envio
function PassoEnvio({ perfil, nome, files, setFiles, voltar, ler, erroEnvio, enviando }: {
  perfil: Perfil; nome: string; files: File[]; setFiles: (f: File[]) => void; voltar: () => void; ler: () => void; erroEnvio: string | null; enviando: boolean
}) {
  const [arrastando, setArrastando] = useState(false)
  const [erroFormato, setErroFormato] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const prof = useRef(0)

  const receber = (lista: FileList | File[]) => {
    const arr = Array.from(lista)
    const ruins = arr.filter(f => !EXTENSOES.includes(extensao(f.name)))
    const bons = arr.filter(f => EXTENSOES.includes(extensao(f.name)))
    setErroFormato(ruins.length ? `${ruins.map(f => f.name).join(', ')}: formato não aceito. Use planilha (.xlsx, .xls, .csv), autos em .pdf ou um .zip.` : null)
    if (bons.length) {
      const chave = (f: File) => `${f.name}:${f.size}`
      const ja = new Set(files.map(chave))
      setFiles([...files, ...bons.filter(f => !ja.has(chave(f)))])
    }
  }
  const onDrop = (e: DragEvent) => { e.preventDefault(); prof.current = 0; setArrastando(false); receber(e.dataTransfer.files) }
  const onEnter = (e: DragEvent) => { e.preventDefault(); prof.current += 1; setArrastando(true) }
  const onLeave = (e: DragEvent) => { e.preventDefault(); prof.current -= 1; if (prof.current <= 0) setArrastando(false) }
  const exemplo = files.some(f => f.name === 'carteira-exemplo.csv')

  return (
    <motion.div variants={{ visivel: { transition: { staggerChildren: 0.05 } } }} initial="oculto" animate="visivel">
      <motion.div variants={surgir} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 16 }}>
        <p className="eyebrow" style={{ color: 'var(--ameixa)', margin: 0 }}>02 · Envio</p>
        <span style={{ fontSize: 13, color: 'var(--tinta-2)' }}>
          {PERFIL_ROTULO[perfil]} · <strong style={{ fontWeight: 600, color: 'var(--tinta)' }}>{nome}</strong> · <button className="nv-texto" onClick={voltar}>alterar</button>
        </span>
      </motion.div>
      <motion.h1 variants={surgir} className="serif" style={{ fontSize: 'clamp(38px, 4.6vw, 56px)', lineHeight: 1.04, margin: '18px 0 12px', letterSpacing: '-.01em', color: 'var(--tinta)' }}>
        Envie a carteira <em style={{ color: 'var(--vinho)' }}>como ela chegou.</em>
      </motion.h1>
      <motion.p variants={surgir} style={{ fontSize: 15.5, lineHeight: 1.6, color: 'var(--tinta-2)', margin: '0 0 30px', maxWidth: 560 }}>
        Uma linha por processo, com o número CNJ. Pode juntar a planilha e os autos em PDF; a avaliação do advogado, se houver, vem como está.
      </motion.p>

      <motion.div variants={surgir}>
        <div role="button" tabIndex={0} aria-label="Arraste os arquivos da carteira ou clique para escolher"
          className={`nv-zona${arrastando ? ' arrastando' : ''}${erroFormato && !files.length ? ' erro' : ''}`}
          onClick={() => input.current?.click()} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.current?.click() } }}
          onDragEnter={onEnter} onDragOver={e => e.preventDefault()} onDragLeave={onLeave} onDrop={onDrop}>
          <motion.span animate={{ y: arrastando ? -4 : 0 }} transition={mola} style={{ color: 'var(--vinho)' }}><IcArquivo /></motion.span>
          <span style={{ fontSize: 17, fontWeight: 500, color: 'var(--tinta)' }}>
            {arrastando ? 'Pode soltar' : files.length ? 'Acrescentar mais arquivos' : 'Arraste os arquivos da carteira ou clique para escolher'}
          </span>
          <span className="mono" style={{ fontSize: 11.5, letterSpacing: '.12em', color: 'var(--ameixa)' }}>XLSX · XLS · CSV · ZIP · PDF</span>
          <input ref={input} type="file" multiple hidden accept={EXTENSOES.join(',')} onChange={e => { if (e.target.files) receber(e.target.files); e.target.value = '' }} />
        </div>

        <AnimatePresence initial={false}>
          {erroFormato && (
            <motion.p key="erro" role="alert" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} transition={suave('base')}
              style={{ margin: 0, overflow: 'hidden', fontSize: 13, color: 'var(--ra)' }}>
              <span style={{ display: 'block', paddingTop: 12 }}>{erroFormato}</span>
            </motion.p>
          )}
        </AnimatePresence>

        <motion.ul layout style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          <AnimatePresence initial={false}>
            {files.map(f => (
              <motion.li key={`${f.name}:${f.size}`} layout initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 12 }} transition={suave('base')}
                style={{ display: 'grid', gridTemplateColumns: '56px 1fr auto auto', alignItems: 'center', gap: 16, padding: '14px 4px', borderBottom: '1px solid var(--linha)' }}>
                <span className="mono" style={{ fontSize: 11, letterSpacing: '.12em', color: 'var(--vinho)', border: '1px solid var(--linha)', padding: '4px 0', textAlign: 'center' }}>
                  {extensao(f.name).slice(1).toUpperCase()}
                </span>
                <span style={{ fontSize: 14.5, color: 'var(--tinta)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {f.name}
                  {f.name === 'carteira-exemplo.csv' && <span className="eyebrow" style={{ marginLeft: 10, fontSize: 10, color: 'var(--rm)' }}>Dados fictícios</span>}
                </span>
                <span className="mono" style={{ fontSize: 12, color: 'var(--tinta-2)' }}>{fmtTamanho(f.size)}</span>
                <button className="nv-remover" aria-label={`Remover ${f.name}`} onClick={() => setFiles(files.filter(x => x !== f))}>×</button>
              </motion.li>
            ))}
          </AnimatePresence>
        </motion.ul>
      </motion.div>

      <motion.div variants={surgir} style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 24, fontSize: 13, color: 'var(--tinta-2)' }}>
        <span style={{ color: 'var(--vinho)', display: 'inline-flex' }}><IcCadeado /></span>
        A carteira fica separada por cliente e o relatório é de uso do comprador.
      </motion.div>

      <AnimatePresence>
        {erroEnvio && (
          <motion.div key="erro-envio" role="alert" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={suave('base')}
            style={{ marginTop: 20, padding: '12px 16px', borderLeft: '2px solid var(--ra)', background: 'rgba(166,58,50,.06)', fontSize: 13.5, color: 'var(--tinta)' }}>
            Não foi possível enviar: {erroEnvio}
          </motion.div>
        )}
      </AnimatePresence>

      <motion.div variants={surgir} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 36, gap: 16, flexWrap: 'wrap' }}>
        <button className="nv-btn nv-secundario" onClick={() => { if (!exemplo) setFiles([...files, arquivoExemplo()]) }} disabled={exemplo}>
          Usar arquivos de exemplo
        </button>
        <button className="nv-btn nv-primario" disabled={!files.length || enviando} onClick={ler}>
          {enviando ? 'Enviando…' : 'Ler a carteira'} <Seta />
        </button>
      </motion.div>
    </motion.div>
  )
}

// ------------------------------------------------------------------ página
export default function NovaPage() {
  const [passo, setPasso] = useState<Passo>('perfil')
  const [fim, setFim] = useState(false) // leitura concluída → trilho em "Resultado"
  const [perfil, setPerfil] = useState<Perfil | null>(null)
  const [nome, setNome] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [erroEnvio, setErroEnvio] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const [job, setJob] = useState<{ job_id: string; carteira: string; inicio: number; tentativa: number } | null>(null)
  const reduz = useReducedMotion()
  // a rolagem é do <main> do AppShell: volta ao topo a cada troca de passo
  useEffect(() => { document.querySelector('main')?.scrollTo({ top: 0, behavior: reduz ? 'auto' : 'smooth' }) }, [passo, reduz])

  const ler = async () => {
    if (!perfil) return
    setErroEnvio(null); setEnviando(true)
    try {
      const r = await api.enviarCarteira(nome.trim(), perfil, files)
      setJob(j => ({ job_id: r.job_id, carteira: r.carteira, inicio: Date.now(), tentativa: (j?.tentativa ?? 0) + 1 }))
      setFim(false); setPasso('leitura')
    } catch (e) {
      setErroEnvio(e instanceof Error ? e.message.replace(/^\{"detail":"|"\}$/g, '') : String(e))
    } finally { setEnviando(false) }
  }

  const trocaPasso = { initial: reduz ? { opacity: 0 } : { opacity: 0, y: 18 }, animate: { opacity: 1, y: 0 }, exit: reduz ? { opacity: 0 } : { opacity: 0, y: -12 }, transition: suave('marco') }

  return (
    <div className="nv-pagina">
      <Arcos />
      <div style={{ position: 'relative', padding: '28px clamp(24px, 4vw, 56px) 56px', maxWidth: 1440, margin: '0 auto' }}>
        <header style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 24, flexWrap: 'wrap', marginBottom: 36 }}>
          <span className="eyebrow" style={{ color: 'var(--gelo-2)' }}>Nova análise</span>
          <LayoutGroup id="trilho-passos"><TrilhoPassos atual={passo === 'leitura' && fim ? 'resultado' : passo} /></LayoutGroup>
        </header>

        <AnimatePresence mode="wait">
          {passo === 'perfil' && (
            <motion.section key="perfil" {...trocaPasso} className="nv-cartao" style={{ maxWidth: 880, margin: '0 auto', padding: 'clamp(32px, 5vw, 64px)' }}>
              <PassoPerfil perfil={perfil} setPerfil={setPerfil} nome={nome} setNome={setNome} seguir={() => setPasso('envio')} />
            </motion.section>
          )}
          {passo === 'envio' && perfil && (
            <motion.section key="envio" {...trocaPasso} className="nv-cartao" style={{ maxWidth: 880, margin: '0 auto', padding: 'clamp(32px, 5vw, 64px)' }}>
              <PassoEnvio perfil={perfil} nome={nome} files={files} setFiles={f => { setFiles(f); setErroEnvio(null) }} voltar={() => setPasso('perfil')}
                ler={ler} erroEnvio={erroEnvio} enviando={enviando} />
            </motion.section>
          )}
          {passo === 'leitura' && job && perfil && (
            <motion.section key={`leitura-${job.tentativa}`} {...trocaPasso}>
              <Leitura jobId={job.job_id} carteira={job.carteira} inicio={job.inicio} nome={nome} perfil={perfil}
                exemplo={files.some(f => f.name === 'carteira-exemplo.csv')}
                onFim={() => setFim(true)} onTentarDeNovo={ler} onTrocarArquivos={() => { setFim(false); setPasso('envio') }} />
            </motion.section>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
