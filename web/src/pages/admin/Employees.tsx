import { useCallback, useEffect, useState } from 'react'
import {
  Alert,
  Button,
  Card,
  Form,
  Input,
  Modal,
  Popconfirm,
  Space,
  Table,
  Tag,
  Typography,
  Upload,
  App as AntApp,
} from 'antd'
import {
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
  UploadOutlined,
} from '@ant-design/icons'
import { request } from '../../api/client'
import type { BatchCreateResult, EmployeeItem, PageData } from '../../api/types'

interface ParsedEmployee {
  username: string
  password: string
  nickname: string
  department: string
}

function parseEmployeeLines(raw: string): ParsedEmployee[] {
  return raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith('#') && !line.toLowerCase().startsWith('username'))
    .map((line) => {
      const parts = line.split(/[,，\t]/).map((s) => s.trim())
      return {
        username: parts[0] ?? '',
        password: parts[1] ?? '',
        nickname: parts[2] ?? '',
        department: parts[3] ?? '',
      }
    })
    .filter((item) => item.username && item.password && item.nickname)
}

export default function Employees() {
  const { message } = AntApp.useApp()
  const [data, setData] = useState<PageData<EmployeeItem>>({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
  })
  const [loading, setLoading] = useState(true)
  const [keyword, setKeyword] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [batchOpen, setBatchOpen] = useState(false)
  const [batchText, setBatchText] = useState('')
  const [batchLoading, setBatchLoading] = useState(false)
  const [batchResult, setBatchResult] = useState<BatchCreateResult | null>(null)
  const [resetTarget, setResetTarget] = useState<EmployeeItem | null>(null)
  const [createForm] = Form.useForm()
  const [resetForm] = Form.useForm()

  const load = useCallback(
    async (page = 1, pageSize = 10, kw = keyword) => {
      setLoading(true)
      try {
        const d = await request<PageData<EmployeeItem>>('/admin/employees', {
          params: { page, page_size: pageSize, keyword: kw },
        })
        setData(d)
      } catch (e) {
        message.error(e instanceof Error ? e.message : '加载失败')
      } finally {
        setLoading(false)
      }
    },
    [keyword, message],
  )

  useEffect(() => {
    let active = true
    request<PageData<EmployeeItem>>('/admin/employees', {
      params: { page: 1, page_size: 10, keyword: '' },
    })
      .then((d) => {
        if (active) setData(d)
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
  }, [message])

  const onCreate = async () => {
    const values = await createForm.validateFields()
    try {
      await request('/admin/employees', { method: 'POST', data: values })
      message.success('员工账号已创建')
      setCreateOpen(false)
      createForm.resetFields()
      load(1, data.page_size)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '创建失败')
    }
  }

  const onBatchImport = async () => {
    const employees = parseEmployeeLines(batchText)
    if (employees.length === 0) {
      message.warning('未解析到有效员工行，请按「用户名,初始密码,姓名,部门」格式输入')
      return
    }
    setBatchLoading(true)
    try {
      const res = await request<BatchCreateResult>('/admin/employees/batch', {
        method: 'POST',
        data: { employees },
      })
      setBatchResult(res)
      message.success(`成功导入 ${res.created_count} 人，跳过 ${res.skipped_count} 人`)
      load(1, data.page_size)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '批量导入失败')
    } finally {
      setBatchLoading(false)
    }
  }

  const onToggleStatus = async (row: EmployeeItem) => {
    try {
      await request(`/admin/employees/${row.id}`, {
        method: 'PUT',
        data: { status: row.status === 1 ? 0 : 1 },
      })
      message.success(row.status === 1 ? '已停用' : '已启用')
      load(data.page, data.page_size)
    } catch (e) {
      message.error(e instanceof Error ? e.message : '操作失败')
    }
  }

  const onReset = async () => {
    const values = await resetForm.validateFields()
    if (!resetTarget) return
    try {
      await request(`/admin/employees/${resetTarget.id}/reset-password`, {
        method: 'POST',
        data: values,
      })
      message.success('密码已重置')
      setResetTarget(null)
      resetForm.resetFields()
    } catch (e) {
      message.error(e instanceof Error ? e.message : '重置失败')
    }
  }

  const parsedPreview = parseEmployeeLines(batchText)

  return (
    <Card
      className="app-card-surface"
      title="员工管理"
      extra={
        <Space>
          <Input
            placeholder="搜索用户名/姓名/部门"
            prefix={<SearchOutlined />}
            allowClear
            style={{ width: 220 }}
            value={keyword}
            onChange={(e) => {
              const kw = e.target.value
              setKeyword(kw)
              if (kw === '') {
                load(1, data.page_size, '')
              }
            }}
            onPressEnter={() => load(1, data.page_size, keyword)}
          />
          <Button icon={<ReloadOutlined />} onClick={() => load(data.page, data.page_size)}>
            刷新
          </Button>
          <Button
            icon={<UploadOutlined />}
            onClick={() => {
              setBatchResult(null)
              setBatchOpen(true)
            }}
          >
            批量导入
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
            新建员工
          </Button>
        </Space>
      }
    >
      <Table<EmployeeItem>
        rowKey="id"
        loading={loading}
        dataSource={data.items}
        scroll={{ x: 900 }}
        pagination={{
          current: data.page,
          pageSize: data.page_size,
          total: data.total,
          onChange: (p, s) => load(p, s),
          showTotal: (t) => `共 ${t} 人`,
        }}
        columns={[
          { title: '用户名', dataIndex: 'username', width: 130, ellipsis: true },
          { title: '姓名', dataIndex: 'nickname', width: 110, ellipsis: true },
          {
            title: '部门',
            dataIndex: 'department',
            width: 120,
            ellipsis: true,
            render: (v: string | null) => v || '—',
          },
          {
            title: '角色',
            dataIndex: 'role',
            width: 90,
            render: (r: string) =>
              r === 'admin' ? <Tag color="gold">管理员</Tag> : <Tag>员工</Tag>,
          },
          {
            title: '状态',
            dataIndex: 'status',
            width: 80,
            render: (s: number) =>
              s === 1 ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>,
          },
          { title: '创建时间', dataIndex: 'created_at', width: 175 },
          {
            title: '操作',
            width: 165,
            fixed: 'right',
            render: (_, row) =>
              row.role === 'admin' ? (
                <span style={{ color: '#999' }}>—</span>
              ) : (
                <Space>
                  <Button size="small" onClick={() => setResetTarget(row)}>
                    重置密码
                  </Button>
                  <Popconfirm
                    title={row.status === 1 ? '停用后该员工将无法登录' : '确认启用该员工？'}
                    onConfirm={() => onToggleStatus(row)}
                  >
                    <Button size="small" danger={row.status === 1}>
                      {row.status === 1 ? '停用' : '启用'}
                    </Button>
                  </Popconfirm>
                </Space>
              ),
          },
        ]}
      />

      <Modal
        title="新建员工账号"
        open={createOpen}
        onOk={onCreate}
        onCancel={() => setCreateOpen(false)}
        okText="创建"
        cancelText="取消"
      >
        <Form form={createForm} layout="vertical">
          <Form.Item
            name="username"
            label="用户名"
            rules={[
              { required: true, message: '请输入用户名' },
              { pattern: /^[a-zA-Z0-9_]+$/, message: '仅允许字母、数字、下划线' },
            ]}
          >
            <Input placeholder="如 zhangsan" />
          </Form.Item>
          <Form.Item
            name="password"
            label="初始密码"
            rules={[{ required: true, min: 6, message: '至少 6 位' }]}
          >
            <Input.Password />
          </Form.Item>
          <Form.Item name="nickname" label="姓名" rules={[{ required: true, message: '请输入姓名' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="department" label="部门">
            <Input placeholder="如 研发部" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="批量导入员工"
        open={batchOpen}
        onOk={onBatchImport}
        confirmLoading={batchLoading}
        onCancel={() => setBatchOpen(false)}
        okText="开始导入"
        cancelText="关闭"
        width={600}
      >
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <Typography.Text type="secondary">
            每行一名员工，格式：<code>用户名,初始密码,姓名,部门</code>（支持 CSV 文件读取，密码至少 6 位）
          </Typography.Text>
          <Upload
            accept=".csv,.txt"
            showUploadList={false}
            beforeUpload={(file) => {
              const reader = new FileReader()
              reader.onload = () => {
                if (typeof reader.result === 'string') {
                  setBatchText(reader.result)
                }
              }
              reader.readAsText(file)
              return false
            }}
          >
            <Button icon={<UploadOutlined />}>从 CSV/TXT 文件导入内容</Button>
          </Upload>
          <Input.TextArea
            rows={7}
            value={batchText}
            onChange={(e) => setBatchText(e.target.value)}
            placeholder={'lisi,pass123456,李四,研发部\nwangwu,pass123456,王五,销售部'}
          />
          <Typography.Text type="secondary">
            已识别有效数据：<Typography.Text strong>{parsedPreview.length}</Typography.Text> 条
          </Typography.Text>
          {batchResult && (
            <Alert
              type={batchResult.skipped_count > 0 ? 'warning' : 'success'}
              showIcon
              message={`导入完成：成功 ${batchResult.created_count} 条，跳过 ${batchResult.skipped_count} 条`}
              description={
                batchResult.skipped.length > 0
                  ? batchResult.skipped.map((s) => `${s.username}（${s.reason}）`).join('；')
                  : undefined
              }
            />
          )}
        </Space>
      </Modal>

      <Modal
        title={`重置密码：${resetTarget?.nickname ?? ''}`}
        open={resetTarget !== null}
        onOk={onReset}
        onCancel={() => setResetTarget(null)}
        okText="重置"
        cancelText="取消"
      >
        <Form form={resetForm} layout="vertical">
          <Form.Item
            name="password"
            label="新密码"
            rules={[{ required: true, min: 6, message: '至少 6 位' }]}
          >
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
