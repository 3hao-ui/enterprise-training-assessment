import { useEffect, useState } from 'react'
import { Button, Card, Col, Progress, Row, Space, Statistic, Table, Tag, Typography, App as AntApp } from 'antd'
import {
  ArrowRightOutlined,
  CheckCircleOutlined,
  FileTextOutlined,
  ReloadOutlined,
  SolutionOutlined,
  TeamOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { request } from '../../api/client'
import type { DashboardAssessmentStat, DashboardOverview } from '../../api/types'

const EMPTY_OVERVIEW: DashboardOverview = {
  total_employees: 0,
  active_employees: 0,
  ready_documents: 0,
  total_assessments: 0,
  open_assessments: 0,
  total_records: 0,
  pass_rate: 0,
  avg_accuracy: 0,
  recent_assessments: [],
}

export default function Dashboard() {
  const { message } = AntApp.useApp()
  const navigate = useNavigate()
  const [data, setData] = useState<DashboardOverview>(EMPTY_OVERVIEW)
  const [loading, setLoading] = useState(true)

  const reload = async () => {
    setLoading(true)
    try {
      const d = await request<DashboardOverview>('/admin/dashboard')
      setData(d)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '加载总览失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    request<DashboardOverview>('/admin/dashboard')
      .then((d) => {
        if (active) setData(d)
      })
      .catch((e) => {
        if (active) message.error(e instanceof Error ? e.message : '加载总览失败')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [message])

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card
        className="app-card-surface"
        title="培训考核数据总览"
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} onClick={reload} loading={loading}>
              刷新
            </Button>
            <Button type="primary" onClick={() => navigate('/admin/assessments')}>
              发布新考核
            </Button>
          </Space>
        }
      >
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={12} lg={6}>
            <Card size="small" style={{ background: '#f8fafc' }}>
              <Statistic
                title="启用员工"
                value={data.active_employees}
                suffix={`/ ${data.total_employees}`}
                prefix={<TeamOutlined style={{ color: '#2563eb' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card size="small" style={{ background: '#f8fafc' }}>
              <Statistic
                title="已就绪培训资料"
                value={data.ready_documents}
                suffix="份"
                prefix={<FileTextOutlined style={{ color: '#0284c7' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card size="small" style={{ background: '#f8fafc' }}>
              <Statistic
                title="进行中考核"
                value={data.open_assessments}
                suffix={`/ ${data.total_assessments}`}
                prefix={<SolutionOutlined style={{ color: '#7c3aed' }} />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <Card size="small" style={{ background: '#f8fafc' }}>
              <Statistic
                title="全量通过率"
                value={data.pass_rate}
                suffix="%"
                prefix={<CheckCircleOutlined style={{ color: '#16a34a' }} />}
              />
              <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                累计提交 {data.total_records} 人次 · 平均正确率 {data.avg_accuracy}%
              </Typography.Text>
            </Card>
          </Col>
        </Row>
      </Card>

      <Card
        className="app-card-surface"
        title="近期考核任务表现"
        extra={
          <Button type="link" onClick={() => navigate('/admin/records')}>
            全部成绩报表 <ArrowRightOutlined />
          </Button>
        }
      >
        <Table<DashboardAssessmentStat>
          rowKey="assessment_id"
          loading={loading}
          pagination={false}
          dataSource={data.recent_assessments}
          columns={[
            { title: '考核名称', dataIndex: 'title', ellipsis: true },
            {
              title: '状态',
              dataIndex: 'status',
              width: 90,
              render: (s: string) =>
                s === 'open' ? <Tag color="green">进行中</Tag> : <Tag>已关闭</Tag>,
            },
            { title: '参考人次', dataIndex: 'total_records', width: 100 },
            {
              title: '通过率',
              dataIndex: 'pass_rate',
              width: 180,
              render: (v: number) => (
                <Progress
                  percent={v}
                  size="small"
                  status={v >= 60 ? 'success' : 'exception'}
                />
              ),
            },
            {
              title: '平均正确率',
              dataIndex: 'avg_accuracy',
              width: 120,
              render: (v: number, row) => (
                <span>
                  {v}% <Typography.Text type="secondary">(及格 {row.pass_accuracy}%)</Typography.Text>
                </span>
              ),
            },
            {
              title: '操作',
              width: 110,
              render: (_, row) => (
                <Button
                  size="small"
                  onClick={() => navigate(`/admin/records?assessment=${row.assessment_id}`)}
                >
                  查看明细
                </Button>
              ),
            },
          ]}
        />
      </Card>
    </Space>
  )
}
