import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { LogOut, Ticket } from 'lucide-react'
import { AuthProvider, useAuth } from './auth'
import { Icon } from './components/Icon'
import { Login, Register } from './pages/Auth'
import { CheckIn } from './pages/CheckIn'
import { Dashboard } from './pages/Dashboard'
import {
  EventDetail,
  EventList,
  PaymentCancel,
  PaymentReturn,
} from './pages/Events'
import { MyTickets, TicketView } from './pages/Tickets'
import './App.css'

// Each tab owns the detail routes underneath it, so it stays lit on sub-pages.
const TABS = [
  {
    to: '/',
    label: 'events',
    owns: (path) => path === '/' || path.startsWith('/events') || path.startsWith('/payment'),
    visible: () => true,
  },
  {
    to: '/tickets',
    label: 'my tickets',
    owns: (path) => path.startsWith('/tickets'),
    visible: (user) => !!user,
  },
  {
    to: '/dashboard',
    label: 'dashboard',
    owns: (path) => path.startsWith('/dashboard') || path.startsWith('/checkin'),
    visible: (user) => user?.role === 'organiser',
  },
]

function Shell({ children }) {
  const { user, clearAuth } = useAuth()
  const nav = useNavigate()
  const { pathname } = useLocation()

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand">
            <Icon as={Ticket} size={20} />
            SETickets
          </Link>
          <nav className="tabs" aria-label="main">
            {TABS.filter((tab) => tab.visible(user)).map((tab) => (
              <Link
                key={tab.to}
                to={tab.to}
                className="tab"
                aria-current={tab.owns(pathname) ? 'page' : undefined}
              >
                {tab.label}
              </Link>
            ))}
          </nav>
          <div className="account">
            {user ? (
              <>
                <span className="account-email" title={user.email}>{user.email}</span>
                <button
                  type="button"
                  className="btn ghost sm"
                  onClick={() => {
                    clearAuth()
                    nav('/')
                  }}
                >
                  <Icon as={LogOut} />
                  log out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn ghost sm">log in</Link>
                <Link to="/register" className="btn sm">register</Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="page">{children}</main>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Shell>
          <Routes>
            <Route path="/" element={<EventList />} />
            <Route path="/events/:eventId" element={<EventDetail />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/tickets" element={<MyTickets />} />
            <Route path="/tickets/:ticketId" element={<TicketView />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/checkin/:eventId" element={<CheckIn />} />
            <Route path="/payment/return" element={<PaymentReturn />} />
            <Route path="/payment/cancel" element={<PaymentCancel />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Shell>
      </AuthProvider>
    </BrowserRouter>
  )
}
