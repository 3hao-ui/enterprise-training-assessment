import { useCallback, useEffect, useState } from 'react'
import { Button, Card, Col, Row, Select, Space, Statistic, Table, Tag, App as AntApp } from 'antd'
import { DownloadOutlined, EyeOutlined, ReloadOutlined } from '@ant-design/icons'
import { useSearchParams } from 'react-router-dom'
import { downloadFile, request } from '../../api/client'
import type {
  AssessmentItem,
  PageData,
  RecordDetail,
  RecordItem,
  RecordsSummary,
} from '../../api/types'
import RecordDetailDrawer from '../../components/RecordDetailDrawer'

const EMPTY_SUMMARY: RecordsSummary = {
  total_records: 0,
  unique_users: 0,
  passed_count: 0,
  pass_rate: 0,
  avg_accuracy: 0,
  avg_duration_seconds: 0,
}

export default function Records() {
  const { message } = AntApp.useApp()
  const [params, setParams] = useSearchParams()
  const assessmentId = params.get('assessment') ?? ''
  const [data, setData] = useState<PageData<RecordItem>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [summary, setSummary] = useState<RecordsSummary>(EMPTY_SUMMARY)
  const [assessments, setAssessments] = useState<AssessmentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [detailOpen, setDetailOpen] = useState(false)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detail, setDetail] = useState<RecordDetail | null>(null)

  const load = useCallback(
    async (page = 1, pageSize = 10, asmt = assessmentId) => {
      setLoading(true)
      try {
        const listUrl = asmt ? `/admin/assessments/${asmt}/records` : '/admin/records'
        const [d, s] = await Promise.all([
          request<PageData<RecordItem>>(listUrl, { params: { page, page_size: pageSize } }),
          request<RecordsSummary>('/admin/records/summary', {
            params: asmt ? { assessment_id: asmt } : {},
          }),
        ])
        setData(d)
        setSummary(s)
      } catch (e) {
        message.error(e instanceof Error ? e.message : '加载失败')
      } finally {
        setLoading(false)
      }
    },
    [assessmentId, message],
  )

  useEffect(() => {
    let active = true
    const listUrl = assessmentId ? `/admin/assessments/${assessmentId}/records` : '/admin/records'
    Promise.all([
      request<PageData<RecordItem>>(listUrl, { params: { page: 1, page_size: 10 } }),
      request<RecordsSummary>('/admin/records/summary', {
        params: assessmentId ? { assessment_id: assessmentId } : {},
      }),
    ])
      .then(([d, s]) => {
        if (!active) return
        setData(d)
        setSummary(s)
      })
      .catch((e) => {
        if (active) message.error(e instanceof Error ? e.message : '加载失败')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [assessmentId, message])

  useEffect(() => {
    let active = true
    request<PageData<AssessmentItem>>('/admin/assessments', { params: { page: 1, page_size: 50 } })
      .then((d) => {
        if (active) setAssessments(d.items)
      })
      .catch((e) => {
        if (active) message.error(e instanceof Error ? e.message : '加载考核列表失败')
      })
    return () => {
      active = false
    }
  }, [message])

  const openDetail = async (recordId: number) => {
    setDetailOpen(true)
    setDetailLoading(true)
    setDetail(null)
    try {
      const d = await request<RecordDetail>(`/admin/records/${recordId}/detail`)
      setDetail(d)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '加载答题明细失败')
    } finally {
      setDetailLoading(false)
    }
  }

  const onExport = async () => {
    setExporting(true)
    try {
      await downloadFile(
        '/admin/records/export',
        assessmentId ? { assessment_id: assessmentId } : {},
        assessmentId ? `records-${assessmentId}.csv` : 'assessment-records.csv',
      )
      message.success('成绩报表已导出')
    } catch (e) {
      message.error(e instanceof Error ? e.message : '导出失败')
    } finally {
      setExporting(false)
    }
  }

  return (
    <Card
      className="app-card-surface"
      title="成绩报表"
      extra={
        <Space>
          <Select
            allowClear
            placeholder="按考核筛选"
            style={{ width: 260 }}
            value={assessmentId || undefined}
            options={assessments.map((a) => ({ label: a.title, value: a.assessment_id }))}
            onChange={(v) => {
              setParams(v ? { assessment: v } : {})
              load(1, data.page_size, v ?? '')
            }}
          />
          <Button icon={<DownloadOutlined />} loading={exporting} onClick={onExport}>
            导出 CSV
          </Button>
          <Button icon={<ReloadOutlined />} onClick={() => load(data.page, data.page_size)}>
            刷新
          </Button>
        </Space>
      }
    >
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col xs={12} sm={6}>
          <Statistic title="全量提交人次" value={summary.total_records} />
        </Col>
        <Col xs={12} sm={6}>
          <Statistic title="参考人数（去重）" value={summary.unique_users} />
        </Col>
        <Col xs={12} sm={6}>
          <Statistic
            title="全量通过率"
            value={summary.pass_rate}
            suffix={`% (${summary.passed_count}/${summary.total_records})`}
            valueStyle={{ color: '#16a34a' }}
          />
        </Col>
        <Col xs={12} sm={6}>
          <Statistic title="全量平均正确率" value={summary.avg_accuracy} suffix="%" />
        </Col>
      </Row>
      <Table<RecordItem>
        rowKey="record_id"
        loading={loading}
        dataSource={data.items}
        scroll={{ x: 980 }}
        pagination={{
          current: data.page,
          pageSize: data.page_size,
          total: data.total,
          onChange: (p, s) => load(p, s),
          showTotal: (t) => `共 ${t} 条成绩`,
        }}
        columns={[
          { title: '考核', dataIndex: 'assessment_title', width: 200, ellipsis: true },
          { title: '员工', dataIndex: 'nickname', width: 100, ellipsis: true },
          { title: '用户名', dataIndex: 'username', width: 130, ellipsis: true },
          {
            title: '部门',
            dataIndex: 'department',
            width: 110,
            ellipsis: true,
            render: (v: string | null) => v || '—',
          },
          {
            title: '正确率',
            dataIndex: 'accuracy',
            width: 90,
            render: (v: number) => `${v}%`,
          },
          {
            title: '结果',
            dataIndex: 'passed',
            width: 85,
            render: (p: boolean) =>
              p ? <Tag color="green">通过</Tag> : <Tag color="red">未通过</Tag>,
          },
          {
            title: '用时',
            dataIndex: 'duration_seconds',
            width: 95,
            render: (s: number) => `${Math.floor(s / 60)}分${s % 60}秒`,
          },
          { title: '提交时间', dataIndex: 'created_at', width: 170 },
          {
            title: '操作',
            width: 100,
            fixed: 'right',
            render: (_, row) => (
              <Button
                size="small"
                icon={<EyeOutlined />}
                onClick={() => openDetail(row.record_id)}
              >
                详情
              </Button>
            ),
          },
        ]}
      />

      <RecordDetailDrawer
        open={detailOpen}
        loading={detailLoading}
        detail={detail}
        onClose={() => setDetailOpen(false)}
      />
    </Card>
  )
}
