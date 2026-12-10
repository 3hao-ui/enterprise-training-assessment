import { Avatar, Button, Layout, Menu, Space, Tag, Typography } from 'antd'
import {
  BarChartOutlined,
  DashboardOutlined,
  FileTextOutlined,
  LogoutOutlined,
  ProfileOutlined,
  SafetyCertificateOutlined,
  SolutionOutlined,
  TeamOutlined,
} from '@ant-design/icons'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../authContext'

const ADMIN_ITEMS = [
  { key: '/admin/dashboard', icon: <DashboardOutlined />, label: '数据总览' },
  { key: '/admin/employees', icon: <TeamOutlined />, label: '员工管理' },
  { key: '/admin/docs', icon: <FileTextOutlined />, label: '培训资料' },
  { key: '/admin/assessments', icon: <SolutionOutlined />, label: '考核任务' },
  { key: '/admin/records', icon: <BarChartOutlined />, label: '成绩报表' },
]

const EMP_ITEMS = [
  { key: '/emp/assessments', icon: <SolutionOutlined />, label: '我的考核' },
  { key: '/emp/records', icon: <ProfileOutlined />, label: '我的成绩' },
]

export default function AppLayout({ role }: { role: 'admin' | 'employee' }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const items = role === 'admin' ? ADMIN_ITEMS : EMP_ITEMS
  const selected = items.find((i) => location.pathname.startsWith(i.key))?.key ?? items[0].key

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Layout.Header
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: '#0f172a',
          paddingInline: 24,
          borderBottom: '1px solid rgba(255,255,255,0.08)',
        }}
      >
        <Space size={10}>
          <SafetyCertificateOutlined style={{ color: '#60a5fa', fontSize: 20 }} />
          <Typography.Text strong style={{ color: '#f8fafc', fontSize: 16, letterSpacing: 0.4 }}>
            企业内部培训智能考核系统
          </Typography.Text>
          <Tag color={role === 'admin' ? 'blue' : 'cyan'} style={{ marginLeft: 4 }}>
            {role === 'admin' ? '管理端' : '员工端'}
          </Tag>
        </Space>
        <Space size={14}>
          <Space size={8}>
            <Avatar size="small" style={{ backgroundColor: '#2563eb' }}>
              {(user?.nickname || 'U').slice(0, 1)}
            </Avatar>
            <Typography.Text style={{ color: '#e2e8f0' }}>
              {user?.nickname}
              {user?.department ? ` · ${user.department}` : ''}
            </Typography.Text>
          </Space>
          <Button
            type="text"
            icon={<LogoutOutlined />}
            style={{ color: '#cbd5e1' }}
            onClick={() => {
              logout()
              navigate('/login', { replace: true })
            }}
          >
            退出
          </Button>
        </Space>
      </Layout.Header>
      <Layout>
        <Layout.Sider
          width={216}
          theme="light"
          style={{ borderRight: '1px solid #e2e8f0', paddingTop: 12 }}
        >
          <Menu
            mode="inline"
            selectedKeys={[selected]}
            items={items}
            onClick={({ key }) => navigate(key)}
            style={{ height: '100%', borderRight: 0, paddingInline: 8 }}
          />
        </Layout.Sider>
        <Layout.Content style={{ padding: 24, background: '#f4f6fb' }}>
          <div style={{ maxWidth: 1280, margin: '0 auto' }}>
            <Outlet />
          </div>
        </Layout.Content>
      </Layout>
    </Layout>
  )
}
