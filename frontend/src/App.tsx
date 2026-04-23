import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import './App.css'

type SourceItem = {
  title: string
  path: string
  source_type: 'document' | 'code' | 'issue' | 'pull_request'
}

type RelatedItem = {
  id: string
  title: string
  url: string
}

type PipelineStep = {
  key: string
  label: string
  status: 'completed' | 'skipped' | 'pending'
  detail: string
}

type RepositoryConfig = {
  repo_name: string
  branch: string
  repo_url: string
  docs_paths: string[]
  code_paths: string[]
  include_pull_requests: boolean
  include_issues: boolean
}

type AssistantResponse = {
  answer: string
  confidence: 'high' | 'medium' | 'low'
  sources: SourceItem[]
  related_files: string[]
  related_prs: RelatedItem[]
  related_issues: RelatedItem[]
  related_commits: RelatedItem[]
  query_type: string
  pipeline_trace: PipelineStep[]
}

type OverviewResponse = {
  project_name: string
  repository: string
  indexing_status: string
  indexed_targets: string[]
  core_modules: Array<{
    name: string
    description: string
  }>
  sample_questions: string[]
  repository_config: RepositoryConfig
}

type IndexingTarget = {
  path: string
  source_type: 'document' | 'code'
  chunk_count: number
}

type IndexingStatusResponse = {
  repo_name: string
  branch: string
  status: string
  last_synced_at: string
  vector_store: string
  embedding_model: string
  total_chunks: number
  targets: IndexingTarget[]
}

type BranchInfo = {
  name: string
  protected: boolean
}

type RepositoryBranchesResponse = {
  repo_name: string
  repo_url: string
  branches: BranchInfo[]
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api'

const fallbackOverview: OverviewResponse = {
  project_name: 'GitHub MCP Based Dev Docs Assistant',
  repository: 'owner/repo-pilot',
  indexing_status: 'MVP scaffold ready',
  indexed_targets: ['README.md', 'docs/', 'CONTRIBUTING.md', 'selected code files'],
  core_modules: [
    {
      name: 'Ingestion',
      description: 'Collect repository docs and normalize them for indexing.',
    },
    {
      name: 'Retriever',
      description: 'Search document chunks and return source-aware context.',
    },
    {
      name: 'GitHub MCP Client',
      description: 'Fetch recent PR, issue, branch, and file context when needed.',
    },
    {
      name: 'Answer Synthesizer',
      description: 'Combine retrieval and MCP outputs into grounded structured responses.',
    },
  ],
  sample_questions: [
    '이 프로젝트 실행 방법이 뭐야?',
    '로그인 로직은 어디에 있어?',
    '최근 인증 관련 변경사항 있었어?',
    '처음 기여하려면 어떤 순서로 보면 돼?',
  ],
  repository_config: {
    repo_name: 'owner/repo-pilot',
    branch: 'main',
    repo_url: 'https://github.com/owner/repo-pilot',
    docs_paths: ['README.md', 'docs/', 'CONTRIBUTING.md'],
    code_paths: ['backend/app/', 'frontend/src/'],
    include_pull_requests: true,
    include_issues: true,
  },
}

const fallbackPipeline: PipelineStep[] = [
  {
    key: 'classify_query',
    label: 'Classify Query',
    status: 'completed',
    detail: 'Question classified into an MVP workflow type.',
  },
  {
    key: 'retrieve_docs',
    label: 'Retrieve Docs',
    status: 'completed',
    detail: 'Indexed documents selected for grounded answer generation.',
  },
  {
    key: 'call_github_mcp',
    label: 'Call GitHub MCP',
    status: 'skipped',
    detail: 'Dynamic repository context was not required in demo mode.',
  },
  {
    key: 'synthesize_answer',
    label: 'Synthesize Answer',
    status: 'completed',
    detail: 'Response assembled with sources and related items.',
  },
]

const fallbackIndexing: IndexingStatusResponse = {
  repo_name: 'owner/repo-pilot',
  branch: 'main',
  status: 'ready_for_mcp_and_rag',
  last_synced_at: '2026-04-23T16:40:00+09:00',
  vector_store: 'Chroma (planned)',
  embedding_model: 'text-embedding-3-large (planned)',
  total_chunks: 58,
  targets: [
    { path: 'README.md', source_type: 'document', chunk_count: 8 },
    { path: 'docs/', source_type: 'document', chunk_count: 21 },
    { path: 'backend/app/', source_type: 'code', chunk_count: 13 },
    { path: 'frontend/src/', source_type: 'code', chunk_count: 11 },
  ],
}

const fallbackAnswer: AssistantResponse = {
  answer:
    '이 화면은 MVP 데모용 기본 응답입니다. 실제 구현에서는 문서 검색 결과와 GitHub MCP 조회 결과를 결합해 답변합니다.',
  confidence: 'medium',
  query_type: 'document_qa',
  sources: [
    { title: 'README.md', path: 'README.md', source_type: 'document' },
    { title: 'docs/setup.md', path: 'docs/setup.md', source_type: 'document' },
  ],
  related_files: ['backend/app/services/assistant.py', 'frontend/src/App.tsx'],
  related_prs: [{ id: '31', title: 'Add source attribution response shape', url: '#' }],
  related_issues: [{ id: '12', title: 'Support onboarding question flow', url: '#' }],
  related_commits: [{ id: 'a1b2c3d', title: 'Initial grounded response scaffold', url: '#' }],
  pipeline_trace: fallbackPipeline,
}

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  })

  if (!response.ok) {
    let detail = `Request failed: ${response.status}`
    try {
      const errorBody = (await response.json()) as { detail?: string }
      if (typeof errorBody.detail === 'string') {
        detail = errorBody.detail
      }
    } catch {
      // Keep the HTTP status fallback when the server does not return JSON.
    }
    throw new Error(detail)
  }

  return response.json() as Promise<T>
}

function SectionCard({
  title,
  subtitle,
  children,
}: {
  title: string
  subtitle?: string
  children: ReactNode
}) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <p className="eyebrow">{title}</p>
          {subtitle ? <h2>{subtitle}</h2> : null}
        </div>
      </div>
      {children}
    </section>
  )
}

function MarkdownBlock({ content }: { content: string }) {
  const lines = content.split('\n')
  const elements: ReactNode[] = []
  let listItems: string[] = []
  let quoteLines: string[] = []
  let codeLines: string[] = []
  let inCodeBlock = false

  function flushList(keyPrefix: string) {
    if (listItems.length === 0) {
      return
    }

    elements.push(
      <ul key={`${keyPrefix}-list-${elements.length}`}>
        {listItems.map((item) => (
          <li key={item}>{renderInline(item)}</li>
        ))}
      </ul>,
    )
    listItems = []
  }

  function flushQuote(keyPrefix: string) {
    if (quoteLines.length === 0) {
      return
    }

    elements.push(
      <blockquote key={`${keyPrefix}-quote-${elements.length}`}>
        {quoteLines.join(' ')}
      </blockquote>,
    )
    quoteLines = []
  }

  lines.forEach((rawLine, index) => {
    const line = rawLine.trimEnd()

    if (line.startsWith('```')) {
      if (inCodeBlock) {
        elements.push(
          <pre key={`code-${index}`}>
            <code>{codeLines.join('\n')}</code>
          </pre>,
        )
        codeLines = []
        inCodeBlock = false
      } else {
        flushList(`before-code-${index}`)
        flushQuote(`before-code-${index}`)
        inCodeBlock = true
      }
      return
    }

    if (inCodeBlock) {
      codeLines.push(rawLine)
      return
    }

    if (!line.trim()) {
      flushList(`blank-${index}`)
      flushQuote(`blank-${index}`)
      return
    }

    if (line.startsWith('## ')) {
      flushList(`h3-${index}`)
      flushQuote(`h3-${index}`)
      elements.push(<h3 key={`h3-${index}`}>{renderInline(line.replace(/^## /, ''))}</h3>)
      return
    }

    if (line.startsWith('# ')) {
      flushList(`h2-${index}`)
      flushQuote(`h2-${index}`)
      elements.push(<h3 key={`h2-${index}`}>{renderInline(line.replace(/^# /, ''))}</h3>)
      return
    }

    if (line.startsWith('### ')) {
      flushList(`h4-${index}`)
      flushQuote(`h4-${index}`)
      elements.push(<h4 key={`h4-${index}`}>{renderInline(line.replace(/^### /, ''))}</h4>)
      return
    }

    if (line.startsWith('- ')) {
      flushQuote(`list-${index}`)
      listItems.push(line.replace(/^- /, ''))
      return
    }

    if (/^\d+\.\s+/.test(line)) {
      flushQuote(`ordered-${index}`)
      listItems.push(line.replace(/^\d+\.\s+/, ''))
      return
    }

    if (line.startsWith('> ')) {
      flushList(`quote-${index}`)
      quoteLines.push(line.replace(/^> /, ''))
      return
    }

    flushList(`p-${index}`)
    flushQuote(`p-${index}`)
    elements.push(<p key={`p-${index}`}>{renderInline(line)}</p>)
  })

  if (inCodeBlock) {
    elements.push(
      <pre key="code-open">
        <code>{codeLines.join('\n')}</code>
      </pre>,
    )
  }

  flushList('end')
  flushQuote('end')

  return <div className="markdown-body">{elements}</div>
}

function renderInline(text: string) {
  const parts = text.split(/(`[^`]+`)/g)

  return parts.map((part, index) => {
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={`${part}-${index}`}>{part.slice(1, -1)}</code>
    }
    return <span key={`${part}-${index}`}>{part}</span>
  })
}

export default function App() {
  const [overview, setOverview] = useState<OverviewResponse>(fallbackOverview)
  const [indexing, setIndexing] = useState<IndexingStatusResponse>(fallbackIndexing)
  const [question, setQuestion] = useState(fallbackOverview.sample_questions[0])
  const [repoUrl, setRepoUrl] = useState(
    'https://github.com/ROWELLI/thorvg.web/tree/main',
  )
  const [repoBranch, setRepoBranch] = useState('main')
  const [branchOptions, setBranchOptions] = useState<BranchInfo[]>([
    { name: 'main', protected: false },
  ])
  const [answer, setAnswer] = useState<AssistantResponse>(fallbackAnswer)
  const [loadingOverview, setLoadingOverview] = useState(true)
  const [asking, setAsking] = useState(false)
  const [connectingRepo, setConnectingRepo] = useState(false)
  const [loadingBranches, setLoadingBranches] = useState(false)
  const [repoError, setRepoError] = useState('')
  const [branchError, setBranchError] = useState('')
  const [backendMode, setBackendMode] = useState<'connected' | 'fallback'>('fallback')

  useEffect(() => {
    let active = true

    async function loadInitialData() {
      try {
        const [overviewData, indexingData] = await Promise.all([
          readJson<OverviewResponse>('/overview'),
          readJson<IndexingStatusResponse>('/indexing/status'),
        ])

        if (!active) {
          return
        }

        setOverview(overviewData)
        setIndexing(indexingData)
        setRepoUrl(overviewData.repository_config.repo_url)
        setRepoBranch(overviewData.repository_config.branch)
        setBranchOptions([{ name: overviewData.repository_config.branch, protected: false }])
        setQuestion(overviewData.sample_questions[0] ?? fallbackOverview.sample_questions[0])
        setBackendMode('connected')
      } catch {
        if (active) {
          setOverview(fallbackOverview)
          setIndexing(fallbackIndexing)
          setBackendMode('fallback')
        }
      } finally {
        if (active) {
          setLoadingOverview(false)
        }
      }
    }

    void loadInitialData()

    return () => {
      active = false
    }
  }, [])

  async function refreshRepositoryViews() {
    const [overviewData, indexingData] = await Promise.all([
      readJson<OverviewResponse>('/overview'),
      readJson<IndexingStatusResponse>('/indexing/status'),
    ])

    setOverview(overviewData)
    setIndexing(indexingData)
  }

  async function handleBranchLookup() {
    setLoadingBranches(true)
    setBranchError('')

    try {
      const data = await readJson<RepositoryBranchesResponse>('/repository/branches', {
        method: 'POST',
        body: JSON.stringify({ repo_url: repoUrl }),
      })
      setBranchOptions(data.branches)
      if (data.branches.length > 0) {
        const matchedBranch = data.branches.find((branch) => branch.name === repoBranch)
        setRepoBranch(matchedBranch?.name ?? data.branches[0].name)
      }
      setBackendMode('connected')
    } catch (error) {
      setBranchError(
        error instanceof Error
          ? error.message
          : '브랜치 목록을 불러오지 못했습니다. 직접 입력은 계속 가능합니다.',
      )
    } finally {
      setLoadingBranches(false)
    }
  }

  async function handleRepositoryConnect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setConnectingRepo(true)
    setRepoError('')

    try {
      await readJson<RepositoryConfig>('/repository/connect', {
        method: 'POST',
        body: JSON.stringify({ repo_url: repoUrl, branch: repoBranch }),
      })
      await refreshRepositoryViews()
      setBackendMode('connected')
      setAnswer({
        ...fallbackAnswer,
        answer: `활성 저장소를 ${repoUrl} / ${repoBranch} 브랜치 기준으로 갱신했습니다. 이제 이 저장소를 기준으로 문서 QA와 구조 요약 흐름을 이어갈 수 있습니다.`,
        related_files: [],
        related_prs: [],
        related_issues: [],
        related_commits: [],
      })
    } catch (error) {
      setRepoError(
        error instanceof Error ? error.message : 'GitHub 저장소 링크 형식을 확인해 주세요.',
      )
    } finally {
      setConnectingRepo(false)
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAsking(true)

    try {
      const data = await readJson<AssistantResponse>('/assistant/query', {
        method: 'POST',
        body: JSON.stringify({ question }),
      })
      setAnswer(data)
      setBackendMode('connected')
    } catch {
      setAnswer({
        ...fallbackAnswer,
        answer: `백엔드 연결 전 데모 응답입니다. 질문: "${question}"`,
      })
      setBackendMode('fallback')
    } finally {
      setAsking(false)
    }
  }

  return (
    <main className="app-shell">
      <div className="background-orb background-orb-left" />
      <div className="background-orb background-orb-right" />

      <section className="hero-card">
        <div>
          <span className="status-pill">
            {backendMode === 'connected' ? 'Backend Connected' : 'Frontend Demo Mode'}
          </span>
          <h1>GitHub MCP 기반 개발문서 어시스턴트</h1>
          <p className="hero-copy">
            저장소 문서 검색과 최신 GitHub 맥락 조회를 분리해, 근거 있는 개발 지원
            응답을 제공하는 MVP 구성을 한 화면에 담았습니다.
          </p>
        </div>

        <div className="hero-metrics">
          <div>
            <span>Repository</span>
            <strong>{overview.repository_config.repo_name}</strong>
          </div>
          <div>
            <span>Branch</span>
            <strong>{overview.repository_config.branch}</strong>
          </div>
          <div>
            <span>Indexing</span>
            <strong>{loadingOverview ? 'Loading...' : indexing.status}</strong>
          </div>
        </div>
      </section>

      <section className="workspace-grid">
        <aside className="workspace-column">
          <SectionCard title="Repository" subtitle={overview.project_name}>
            <form className="repo-form" onSubmit={handleRepositoryConnect}>
              <label htmlFor="repo-url">GitHub Repo URL</label>
              <input
                id="repo-url"
                type="url"
                value={repoUrl}
                onChange={(event) => setRepoUrl(event.target.value)}
                placeholder="https://github.com/owner/repo/tree/main"
              />
              <label htmlFor="repo-branch">Branch</label>
              <input
                id="repo-branch"
                type="text"
                value={repoBranch}
                onChange={(event) => setRepoBranch(event.target.value)}
                placeholder="main"
                list="branch-options"
              />
              <datalist id="branch-options">
                {branchOptions.map((branch) => (
                  <option key={branch.name} value={branch.name}>
                    {branch.name}
                  </option>
                ))}
              </datalist>
              <div className="repo-actions">
                <button type="button" disabled={loadingBranches} onClick={() => void handleBranchLookup()}>
                  {loadingBranches ? '브랜치 조회 중...' : '브랜치 불러오기'}
                </button>
                <button type="submit" disabled={connectingRepo}>
                  {connectingRepo ? '연결 중...' : '레포 연결'}
                </button>
              </div>
              {branchOptions.length > 0 ? (
                <div className="branch-list">
                  {branchOptions.slice(0, 8).map((branch) => (
                    <button
                      key={branch.name}
                      type="button"
                      className={`branch-chip${repoBranch === branch.name ? ' branch-chip-active' : ''}`}
                      onClick={() => setRepoBranch(branch.name)}
                    >
                      {branch.name}
                    </button>
                  ))}
                </div>
              ) : null}
              {repoError ? <p className="form-error">{repoError}</p> : null}
              {branchError ? <p className="form-error">{branchError}</p> : null}
            </form>
            <div className="stack-list">
              <div className="soft-row">
                <span>Repo</span>
                <strong>{overview.repository_config.repo_name}</strong>
              </div>
              <div className="soft-row">
                <span>Docs Paths</span>
                <strong>{overview.repository_config.docs_paths.join(', ')}</strong>
              </div>
              <div className="soft-row">
                <span>Code Paths</span>
                <strong>{overview.repository_config.code_paths.join(', ')}</strong>
              </div>
              <div className="soft-row">
                <span>GitHub Context</span>
                <strong>
                  {overview.repository_config.include_pull_requests ? 'PR' : ''}{' '}
                  {overview.repository_config.include_issues ? '/ Issue' : ''}
                </strong>
              </div>
            </div>
          </SectionCard>

          <SectionCard title="Architecture" subtitle="Core Modules">
            <div className="stack-list">
              {overview.core_modules.map((module) => (
                <article key={module.name} className="module-card">
                  <h3>{module.name}</h3>
                  <p>{module.description}</p>
                </article>
              ))}
            </div>
          </SectionCard>

          <SectionCard title="Indexing" subtitle={`${indexing.total_chunks} chunks prepared`}>
            <div className="stack-list compact-gap">
              {indexing.targets.map((target) => (
                <div key={target.path} className="soft-row">
                  <span>
                    {target.source_type} · {target.chunk_count} chunks
                  </span>
                  <strong>{target.path}</strong>
                </div>
              ))}
            </div>
          </SectionCard>
        </aside>

        <section className="workspace-column workspace-column-main">
          <SectionCard title="Ask" subtitle="Question Workspace">
            <form className="question-form" onSubmit={handleSubmit}>
              <label htmlFor="question">질문</label>
              <textarea
                id="question"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="예: 최근 인증 관련 변경사항 있었어?"
                rows={5}
              />
              <div className="question-actions">
                <button type="submit" disabled={asking}>
                  {asking ? '분석 중...' : '질문하기'}
                </button>
                <div className="suggestion-list">
                  {overview.sample_questions.slice(0, 4).map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      className="chip"
                      onClick={() => setQuestion(sample)}
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>
            </form>
          </SectionCard>

          <SectionCard title="Answer" subtitle="Grounded Response">
            <div className="answer-meta">
              <span className="meta-pill">{answer.query_type}</span>
              <span className="meta-pill">confidence: {answer.confidence}</span>
            </div>
            <div className="answer-body">
              <MarkdownBlock content={answer.answer} />
            </div>
          </SectionCard>

          <SectionCard title="Workflow" subtitle="Pipeline Trace">
            <div className="stack-list compact-gap">
              {answer.pipeline_trace.map((step) => (
                <article key={step.key} className={`trace-card trace-${step.status}`}>
                  <div className="trace-header">
                    <strong>{step.label}</strong>
                    <span className="trace-badge">{step.status}</span>
                  </div>
                  <p>{step.detail}</p>
                </article>
              ))}
            </div>
          </SectionCard>
        </section>

        <aside className="workspace-column">
          <SectionCard title="Sources" subtitle="Evidence">
            <div className="stack-list">
              {answer.sources.map((source) => (
                <article key={`${source.path}-${source.title}`} className="source-card">
                  <span className="source-kind">{source.source_type}</span>
                  <h3>{source.title}</h3>
                  <p>{source.path}</p>
                </article>
              ))}
            </div>
          </SectionCard>

          <SectionCard title="Related" subtitle="Files / PRs / Issues">
            <div className="stack-list compact-gap">
              {answer.related_files.map((file) => (
                <div key={file} className="soft-row">
                  <span>File</span>
                  <strong>{file}</strong>
                </div>
              ))}
              {answer.related_prs.map((pr) => (
                <div key={pr.id} className="soft-row">
                  <span>PR #{pr.id}</span>
                  <strong>{pr.title}</strong>
                </div>
              ))}
              {answer.related_issues.map((issue) => (
                <div key={issue.id} className="soft-row">
                  <span>Issue #{issue.id}</span>
                  <strong>{issue.title}</strong>
                </div>
              ))}
              {answer.related_commits.map((commit) => (
                <div key={commit.id} className="soft-row">
                  <span>Commit {commit.id}</span>
                  <strong>{commit.title}</strong>
                </div>
              ))}
            </div>
          </SectionCard>
        </aside>
      </section>
    </main>
  )
}
