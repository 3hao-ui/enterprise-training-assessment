import { useEffect, useState } from 'react'
import { Button, Card, Form, Input, Space, Tag, Typography, App as AntApp } from 'antd'
import { LockOutlined, SafetyCertificateOutlined, UserOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../authContext'

export default function Login() {
  const { login, user } = useAuth()
  const { message } = AntApp.useApp()
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (user) {
      navigate(user.role === 'admin' ? '/admin/dashboard' : '/emp/assessments', { replace: true })
    }
  }, [user, navigate])

  const onFinish = async (values: { username: string; password: string }) => {
    setLoading(true)
    try {
      const logged = await login(values.username, values.password)
      message.success(`欢迎，${logged.nickname}`)
      navigate(logged.role === 'admin' ? '/admin/dashboard' : '/emp/assessments', { replace: true })
    } catch (e) {
      message.error(e instanceof Error ? e.message : '登录失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 24,
        background: 'radial-gradient(circle at top left, #dbeafe 0%, #eff6ff 35%, #f8fafc 100%)',
      }}
    >
      <Card
        style={{
          width: 420,
          borderRadius: 16,
          boxShadow: '0 20px 45px rgba(15, 23, 42, 0.08)',
          border: '1px solid #e2e8f0',
        }}
      >
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: 12,
              background: 'linear-gradient(135deg, #2563eb, #1d4ed8)',
              color: '#fff',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: 22,
              marginBottom: 12,
            }}
          >
            <SafetyCertificateOutlined />
          </div>
          <Typography.Title level={3} style={{ margin: 0 }}>
            企业内部培训智能考核系统
          </Typography.Title>
          <Typography.Paragraph type="secondary" style={{ marginTop: 6, marginBottom: 12 }}>
            输入企业账号登录，系统按角色自动进入管理端或员工端
          </Typography.Paragraph>
          <Space wrap size={[6, 6]} style={{ justifyContent: 'center' }}>
            <Tag color="blue">RAG 资料出题</Tag>
            <Tag color="green">服务端防作弊判分</Tag>
            <Tag color="purple">AI 复盘报告</Tag>
          </Space>
        </div>
        <Form layout="vertical" onFinish={onFinish} size="large">
          <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input prefix={<UserOutlined />} placeholder="用户名" autoComplete="username" />
          </Form.Item>
          <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password
              prefix={<LockOutlined />}
              placeholder="密码"
              autoComplete="current-password"
            />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0 }}>
            <Button type="primary" htmlType="submit" loading={loading} block>
              登 录
            </Button>
          </Form.Item>
        </Form>
      </Card>
    </div>
  )
}
