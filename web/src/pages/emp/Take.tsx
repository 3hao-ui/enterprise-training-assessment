import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Progress,
  Radio,
  Result,
  Space,
  Spin,
  Statistic,
  Tag,
  Typography,
  App as AntApp,
} from 'antd'
import { ClockCircleOutlined, FileTextOutlined } from '@ant-design/icons'
import { useNavigate, useParams } from 'react-router-dom'
import { request } from '../../api/client'
import { useAuth } from '../../authContext'
import type {
  AnswerCheckResult,
  AssessmentStart,
  AssessmentStartTask,
  PublicQuestion,
  SubmitResult,
} from '../../api/types'

const TYPE_TEXT: Record<PublicQuestion['type'], string> = {
  single: '单选题',
  multiple: '多选题',
  judge: '判断题',
}

interface PersistedExamState {
  start: AssessmentStart
  index: number
  answers: Record<string, string[]>
  durations: Record<string, number>
  feedbacks: Record<string, AnswerCheckResult>
  expireAtMs: number
}

function computeExpireAtMs(start: AssessmentStart): number {
  const windowMs = (start.window_minutes || 30) * 60 * 1000
  if (start.started_at) {
    const parsed = Date.parse(start.started_at.replace(' ', 'T'))
    if (!Number.isNaN(parsed)) {
      return parsed + windowMs
    }
  }
  return Date.now() + windowMs
}

function formatCountdown(seconds: number): string {
  const clamped = Math.max(0, seconds)
  const m = Math.floor(clamped / 60)
  const s = clamped % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

export default function Take() {
  const { assessmentId = '' } = useParams()
  const { user } = useAuth()
  const { message } = AntApp.useApp()
  const navigate = useNavigate()

  const storageKey = `exam_session_${assessmentId}_${user?.id ?? 'anon'}`

  const [phase, setPhase] = useState<'loading' | 'answering' | 'submitting' | 'result' | 'error'>('loading')
  const [loadingTip, setLoadingTip] = useState('正在创建出题任务…')
  const [start, setStart] = useState<AssessmentStart | null>(null)
  const [index, setIndex] = useState(0)
  const [selection, setSelection] = useState<string[]>([])
  const [checking, setChecking] = useState(false)
  const [feedbacks, setFeedbacks] = useState<Record<string, AnswerCheckResult>>({})
  const [expireAtMs, setExpireAtMs] = useState<number>(0)
  const [remainingSec, setRemainingSec] = useState<number>(0)
  const [errorMsg, setErrorMsg] = useState('')
  const [result, setResult] = useState<SubmitResult | null>(null)

  const durations = useRef<Record<string, number>>({})
  const answersRef = useRef<Record<string, string[]>>({})
  const questionStart = useRef<number>(0)

  const persistProgress = (
    nextStart: AssessmentStart,
    nextIndex: number,
    nextFeedbacks: Record<string, AnswerCheckResult>,
    nextExpireAtMs: number,
  ) => {
    const payload: PersistedExamState = {
      start: nextStart,
      index: nextIndex,
      answers: answersRef.current,
      durations: durations.current,
      feedbacks: nextFeedbacks,
      expireAtMs: nextExpireAtMs,
    }
    sessionStorage.setItem(storageKey, JSON.stringify(payload))
  }

  useEffect(() => {
    let cancelled = false

    const restoreOrStart = async () => {
      const raw = sessionStorage.getItem(storageKey)
      if (raw) {
        try {
          const saved = JSON.parse(raw) as PersistedExamState
          if (saved.start && saved.expireAtMs > Date.now()) {
            const currentQ = saved.start.questions[saved.index]
            answersRef.current = saved.answers ?? {}
            durations.current = saved.durations ?? {}
            questionStart.current = Date.now()
            if (!cancelled) {
              setStart(saved.start)
              setIndex(saved.index)
              setSelection(currentQ ? saved.answers[currentQ.id] ?? [] : [])
              setFeedbacks(saved.feedbacks ?? {})
              setExpireAtMs(saved.expireAtMs)
              setRemainingSec(Math.max(0, Math.floor((saved.expireAtMs - Date.now()) / 1000)))
              setPhase('answering')
            }
            return
          }
          sessionStorage.removeItem(storageKey)
        } catch {
          sessionStorage.removeItem(storageKey)
        }
      }

      try {
        const created = await request<{ task_id: string }>(
          `/assessments/${assessmentId}/start/async`,
          { method: 'POST' },
        )
        if (cancelled) return
        setLoadingTip('AI 正在基于企业培训资料出题，请稍候…')

        let attempts = 0
        while (!cancelled && attempts < 90) {
          attempts += 1
          const task = await request<AssessmentStartTask>(
            `/assessments/${assessmentId}/start/tasks/${created.task_id}`,
          )
          if (cancelled) return
          if (task.status === 'completed' && task.result) {
            const exp = computeExpireAtMs(task.result)
            questionStart.current = Date.now()
            answersRef.current = {}
            durations.current = {}
            setStart(task.result)
            setIndex(0)
            setSelection([])
            setFeedbacks({})
            setExpireAtMs(exp)
            setRemainingSec(Math.max(0, Math.floor((exp - Date.now()) / 1000)))
            setPhase('answering')
            persistProgress(task.result, 0, {}, exp)
            return
          }
          if (task.status === 'failed') {
            throw new Error(task.error_message || '出题失败，请稍后重试')
          }
          await new Promise((resolve) => window.setTimeout(resolve, 2000))
        }
        throw new Error('出题等待超时，请返回重试')
      } catch (e) {
        if (cancelled) return
        setErrorMsg(e instanceof Error ? e.message : '开始考核失败')
        setPhase('error')
      }
    }

    void restoreOrStart()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assessmentId, storageKey])

  useEffect(() => {
    if (phase !== 'answering' || expireAtMs <= 0) return
    const timer = window.setInterval(() => {
      setRemainingSec(Math.max(0, Math.floor((expireAtMs - Date.now()) / 1000)))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [phase, expireAtMs])

  const currentQuestion = start?.questions[index]
  const currentFeedback = currentQuestion ? feedbacks[currentQuestion.id] : undefined
  const revealed = Boolean(currentFeedback)

  const progressPercent = useMemo(() => {
    if (!start || start.questions.length === 0) return 0
    return Math.round(((index + (revealed ? 1 : 0)) / start.questions.length) * 100)
  }, [start, index, revealed])

  if (phase === 'loading' || phase === 'submitting') {
    return (
      <Card className="app-card-surface">
        <div style={{ textAlign: 'center', padding: 64 }}>
          <Spin size="large" />
          <Typography.Paragraph style={{ marginTop: 16 }}>
            {phase === 'loading' ? loadingTip : '正在提交并生成 AI 复盘报告…'}
          </Typography.Paragraph>
        </div>
      </Card>
    )
  }

  if (phase === 'error') {
    return (
      <Card className="app-card-surface">
        <Result
          status="warning"
          title="无法开始考核"
          subTitle={errorMsg}
          extra={
            <Button type="primary" onClick={() => navigate('/emp/assessments')}>
              返回我的考核
            </Button>
          }
        />
      </Card>
    )
  }

  if (phase === 'result' && result && start) {
    return (
      <Card className="app-card-surface">
        <Result
          status={result.passed ? 'success' : 'warning'}
          title={result.passed ? '考核通过' : '未达及格线'}
          subTitle={`正确率 ${result.accuracy}%（及格线 ${start.pass_accuracy}%）`}
          extra={
            <Space>
              <Button onClick={() => navigate('/emp/records')}>查看我的成绩</Button>
              <Button type="primary" onClick={() => navigate('/emp/assessments')}>
                返回我的考核
              </Button>
            </Space>
          }
        >
          <div style={{ textAlign: 'left', maxWidth: 720, margin: '0 auto' }}>
            <Statistic title="正确率" value={result.accuracy} suffix="%" style={{ marginBottom: 24 }} />
            <Typography.Title level={5}>掌握较好</Typography.Title>
            <Space wrap>
              {result.report.mastered_points.length === 0 ? (
                <Tag>暂无</Tag>
              ) : (
                result.report.mastered_points.map((p) => (
                  <Tag color="green" key={p}>
                    {p}
                  </Tag>
                ))
              )}
            </Space>
            <Typography.Title level={5} style={{ marginTop: 16 }}>
              薄弱知识点
            </Typography.Title>
            <Space wrap>
              {result.report.weak_points.length === 0 ? (
                <Tag>无</Tag>
              ) : (
                result.report.weak_points.map((p) => (
                  <Tag color="red" key={p}>
                    {p}
                  </Tag>
                ))
              )}
            </Space>
            <Typography.Title level={5} style={{ marginTop: 16 }}>
              知识总结
            </Typography.Title>
            <ul>
              {result.report.three_line_summary.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
            <Typography.Title level={5}>后续建议</Typography.Title>
            <ul>
              {result.report.advice.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
            <Alert type="info" showIcon message={result.report.share_quote} />
          </div>
        </Result>
      </Card>
    )
  }

  if (!start || !currentQuestion) return null
  const isLast = index === start.questions.length - 1

  const onCheckAnswer = async () => {
    setChecking(true)
    const elapsed = Math.max(0, Date.now() - questionStart.current)
    durations.current[currentQuestion.id] = elapsed
    answersRef.current[currentQuestion.id] = selection

    try {
      const checkRes = await request<AnswerCheckResult>(`/assessments/${assessmentId}/answer`, {
        method: 'POST',
        data: {
          quiz_id: start.quiz_id,
          question_id: currentQuestion.id,
          selected_answers: selection,
        },
      })
      const nextFeedbacks = { ...feedbacks, [currentQuestion.id]: checkRes }
      setFeedbacks(nextFeedbacks)
      persistProgress(start, index, nextFeedbacks, expireAtMs)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '判分失败')
    } finally {
      setChecking(false)
    }
  }

  const onNext = async () => {
    if (!isLast) {
      const nextIdx = index + 1
      const nextQ = start.questions[nextIdx]
      setIndex(nextIdx)
      setSelection(answersRef.current[nextQ.id] ?? [])
      questionStart.current = Date.now()
      persistProgress(start, nextIdx, feedbacks, expireAtMs)
      return
    }
    setPhase('submitting')
    try {
      const answers = start.questions.map((q) => ({
        question_id: q.id,
        selected_answers: answersRef.current[q.id] ?? [],
        duration_ms: durations.current[q.id] ?? 0,
      }))
      const r = await request<SubmitResult>(`/assessments/${assessmentId}/submit`, {
        method: 'POST',
        data: { quiz_id: start.quiz_id, answers },
      })
      sessionStorage.removeItem(storageKey)
      setResult(r)
      setPhase('result')
    } catch (e) {
      message.error(e instanceof Error ? e.message : '提交失败')
      setPhase('answering')
    }
  }

  const isLowTime = remainingSec > 0 && remainingSec <= 300
  const isTimedOut = remainingSec === 0 && expireAtMs > 0

  return (
    <Card
      className="app-card-surface"
      title={start.title}
      extra={
        <Space size={16}>
          <Tag
            icon={<ClockCircleOutlined />}
            color={isTimedOut ? 'error' : isLowTime ? 'warning' : 'blue'}
            style={{ fontSize: 13, padding: '4px 10px' }}
          >
            {isTimedOut ? '作答窗口已超时' : `剩余 ${formatCountdown(remainingSec)}`}
          </Tag>
          <Progress type="circle" size={40} percent={progressPercent} />
        </Space>
      }
    >
      {isTimedOut && (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
          message={`已超过 ${start.window_minutes} 分钟作答窗口，请返回「我的考核」重新开始`}
          action={
            <Button
              size="small"
              onClick={() => {
                sessionStorage.removeItem(storageKey)
                navigate('/emp/assessments')
              }}
            >
              返回列表
            </Button>
          }
        />
      )}

      <Space wrap style={{ marginBottom: 12 }}>
        <Tag color="geekblue">
          第 {index + 1} / {start.questions.length} 题
        </Tag>
        <Tag>{TYPE_TEXT[currentQuestion.type]}</Tag>
        <Tag color="purple">知识点：{currentQuestion.knowledge_point}</Tag>
      </Space>

      <Typography.Title level={4} style={{ marginTop: 4, marginBottom: 20 }}>
        {currentQuestion.stem}
      </Typography.Title>

      {currentQuestion.type === 'multiple' ? (
        <Checkbox.Group
          value={selection}
          disabled={revealed}
          onChange={(v) => setSelection(v as string[])}
          style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
        >
          {currentQuestion.options.map((o) => {
            const active = selection.includes(o.key)
            return (
              <label
                key={o.key}
                className={`exam-option-card ${active ? 'exam-option-card-selected' : ''}`}
              >
                <Checkbox value={o.key}>
                  <span style={{ fontWeight: 500 }}>{o.key}.</span> {o.text}
                </Checkbox>
              </label>
            )
          })}
        </Checkbox.Group>
      ) : (
        <Radio.Group
          value={selection[0]}
          disabled={revealed}
          onChange={(e) => setSelection([e.target.value])}
          style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
        >
          {currentQuestion.options.map((o) => {
            const active = selection[0] === o.key
            return (
              <label
                key={o.key}
                className={`exam-option-card ${active ? 'exam-option-card-selected' : ''}`}
              >
                <Radio value={o.key}>
                  <span style={{ fontWeight: 500 }}>{o.key}.</span> {o.text}
                </Radio>
              </label>
            )
          })}
        </Radio.Group>
      )}

      {currentFeedback && (
        <Space direction="vertical" size={12} style={{ width: '100%', marginTop: 18 }}>
          <Alert
            type={currentFeedback.is_correct ? 'success' : 'error'}
            showIcon
            message={
              currentFeedback.is_correct
                ? '回答正确'
                : `回答错误，正确答案：${currentFeedback.correct_answers.join('、')}`
            }
            description={currentFeedback.explanation}
          />
          {currentFeedback.source_quote && (
            <Alert
              type="info"
              icon={<FileTextOutlined />}
              showIcon
              message="培训资料原文依据"
              description={currentFeedback.source_quote}
            />
          )}
        </Space>
      )}

      <div style={{ marginTop: 24, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          支持刷新断点续答 · 判分在服务端完成
        </Typography.Text>
        <Space>
          {!revealed ? (
            <Button
              type="primary"
              loading={checking}
              disabled={selection.length === 0 || isTimedOut}
              onClick={onCheckAnswer}
            >
              提交答案
            </Button>
          ) : (
            <Button type="primary" disabled={isTimedOut} onClick={onNext}>
              {isLast ? '交卷并查看复盘报告' : '下一题'}
            </Button>
          )}
        </Space>
      </div>
    </Card>
  )
}
