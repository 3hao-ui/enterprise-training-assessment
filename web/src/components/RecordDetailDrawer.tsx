import { Alert, Card, Descriptions, Divider, Drawer, Space, Spin, Tag, Typography } from 'antd'
import { CheckCircleOutlined, CloseCircleOutlined, FileTextOutlined } from '@ant-design/icons'
import type { RecordDetail } from '../api/types'

const TYPE_TEXT: Record<string, string> = {
  single: '单选题',
  multiple: '多选题',
  judge: '判断题',
}

interface Props {
  open: boolean
  loading: boolean
  detail: RecordDetail | null
  onClose: () => void
}

export default function RecordDetailDrawer({ open, loading, detail, onClose }: Props) {
  const answerMap = new Map(
    (detail?.answer_records ?? []).map((item) => [item.question_id, item]),
  )

  return (
    <Drawer
      title={detail ? `考核明细 · ${detail.record.assessment_title}` : '考核明细'}
      open={open}
      onClose={onClose}
      width={720}
      destroyOnClose
    >
      {loading ? (
        <div style={{ textAlign: 'center', padding: 64 }}>
          <Spin size="large" />
        </div>
      ) : !detail ? (
        <Alert type="info" message="暂无明细数据" />
      ) : (
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Descriptions bordered size="small" column={2}>
            <Descriptions.Item label="员工">{detail.record.nickname}</Descriptions.Item>
            <Descriptions.Item label="部门">{detail.record.department || '—'}</Descriptions.Item>
            <Descriptions.Item label="正确率">
              <Typography.Text strong>{detail.record.accuracy}%</Typography.Text>
            </Descriptions.Item>
            <Descriptions.Item label="结果">
              {detail.record.passed ? (
                <Tag color="green">通过</Tag>
              ) : (
                <Tag color="red">未通过</Tag>
              )}
            </Descriptions.Item>
            <Descriptions.Item label="用时">
              {Math.floor(detail.record.duration_seconds / 60)}分
              {detail.record.duration_seconds % 60}秒
            </Descriptions.Item>
            <Descriptions.Item label="提交时间">{detail.record.created_at}</Descriptions.Item>
          </Descriptions>

          {detail.report && (
            <Card size="small" title="AI 复盘报告" style={{ background: '#f8fafc' }}>
              <Space direction="vertical" size={10} style={{ width: '100%' }}>
                <div>
                  <Typography.Text strong>掌握较好：</Typography.Text>
                  <Space wrap size={[4, 4]} style={{ marginLeft: 8 }}>
                    {detail.report.mastered_points.length === 0 ? (
                      <Tag>暂无</Tag>
                    ) : (
                      detail.report.mastered_points.map((p) => (
                        <Tag
                          color="green"
                          key={p}
                          style={{ whiteSpace: 'normal', height: 'auto', lineHeight: '20px' }}
                        >
                          {p}
                        </Tag>
                      ))
                    )}
                  </Space>
                </div>
                <div>
                  <Typography.Text strong>薄弱知识点：</Typography.Text>
                  <Space wrap size={[4, 4]} style={{ marginLeft: 8 }}>
                    {detail.report.weak_points.length === 0 ? (
                      <Tag>无</Tag>
                    ) : (
                      detail.report.weak_points.map((p) => (
                        <Tag
                          color="red"
                          key={p}
                          style={{ whiteSpace: 'normal', height: 'auto', lineHeight: '20px' }}
                        >
                          {p}
                        </Tag>
                      ))
                    )}
                  </Space>
                </div>
                <div>
                  <Typography.Text strong>核心总结：</Typography.Text>
                  <ul style={{ margin: '6px 0 0 18px', padding: 0 }}>
                    {detail.report.three_line_summary.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <Typography.Text strong>改进建议：</Typography.Text>
                  <ul style={{ margin: '6px 0 0 18px', padding: 0 }}>
                    {detail.report.advice.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
                <Alert type="info" showIcon message={detail.report.share_quote} />
              </Space>
            </Card>
          )}

          <Divider style={{ margin: '8px 0' }}>逐题作答明细（{detail.questions.length} 题）</Divider>

          {detail.questions.map((q, idx) => {
            const ans = answerMap.get(q.id)
            const isCorrect = ans?.is_correct ?? false
            return (
              <Card
                key={q.id}
                size="small"
                style={{
                  borderColor: isCorrect ? '#bbf7d0' : '#fecaca',
                  background: isCorrect ? '#f0fdf4' : '#fef2f2',
                }}
              >
                <Space direction="vertical" size={8} style={{ width: '100%' }}>
                  <Space style={{ justifyContent: 'space-between', width: '100%' }}>
                    <Space>
                      {isCorrect ? (
                        <Tag icon={<CheckCircleOutlined />} color="success">
                          正确
                        </Tag>
                      ) : (
                        <Tag icon={<CloseCircleOutlined />} color="error">
                          错误
                        </Tag>
                      )}
                      <Tag>{TYPE_TEXT[q.type] ?? q.type}</Tag>
                      <Tag color="blue">{q.knowledge_point}</Tag>
                    </Space>
                    <Typography.Text type="secondary">第 {idx + 1} 题</Typography.Text>
                  </Space>
                  <Typography.Text strong>{q.stem}</Typography.Text>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                    {q.options.map((o) => {
                      const picked = ans?.selected_answers.includes(o.key)
                      const right = q.answer.includes(o.key)
                      return (
                        <div key={o.key} style={{ fontSize: 13 }}>
                          <Typography.Text
                            strong={picked || right}
                            type={right ? 'success' : picked ? 'danger' : undefined}
                          >
                            {o.key}. {o.text}
                            {right ? '（标准答案）' : ''}
                            {picked && !right ? '（员工选择）' : ''}
                          </Typography.Text>
                        </div>
                      )
                    })}
                  </div>
                  <Typography.Paragraph type="secondary" style={{ margin: 0, fontSize: 13 }}>
                    解析：{q.explanation}
                  </Typography.Paragraph>
                  {q.source_quote && (
                    <Alert
                      type="info"
                      icon={<FileTextOutlined />}
                      showIcon
                      message="培训资料原文依据"
                      description={q.source_quote}
                    />
                  )}
                </Space>
              </Card>
            )
          })}
        </Space>
      )}
    </Drawer>
  )
}
