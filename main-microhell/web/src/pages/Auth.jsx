import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner } from '../components/Banner'
import { Field } from '../components/Field'
import { Spinner } from '../components/Icon'

export function Login() {
  const nav = useNavigate()
  const { setAuth } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const data = await api('/auth/login', { method: 'POST', body: { email, password } })
      setAuth(data.access_token, data.user)
      nav(data.user.role === 'organiser' ? '/dashboard' : '/')
    } catch (ex) {
      setError(ex)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack narrower">
      <header className="page-head">
        <h1>log in</h1>
        <p className="lede">buy tickets or run the door. thats the whole app.</p>
      </header>

      <ErrorBanner error={error} title="couldnt log you in" />

      <form className="form section" onSubmit={onSubmit}>
        <Field label="email">
          <input
            className="input"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </Field>
        <Field label="password">
          <input
            className="input"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <button className="btn" disabled={busy}>
          {busy && <Spinner />}
          {busy ? 'loging in…' : 'log in'}
        </button>
      </form>

      <p className="note">
        temp acounts only. this login is a stand-in untill clerk (or somthing like it) shows up.
      </p>
      <p className="note">
        no temp acount yet? <Link to="/register">make one</Link>
      </p>
    </div>
  )
}

export function Register() {
  const nav = useNavigate()
  const { setAuth } = useAuth()
  const [form, setForm] = useState({
    email: '', password: '', name: '', role: 'attendee', org_name: '',
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  function set(k, v) {
    setForm((f) => ({ ...f, [k]: v }))
  }

  async function onSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const body = {
        email: form.email,
        password: form.password,
        name: form.name || null,
        role: form.role,
        org_name: form.role === 'organiser' ? form.org_name || null : null,
      }
      const data = await api('/auth/register', { method: 'POST', body })
      setAuth(data.access_token, data.user)
      nav(data.user.role === 'organiser' ? '/dashboard' : '/')
    } catch (ex) {
      setError(ex)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack narrower">
      {/* not a real IdP — yeet this whole page when Clerk shows up */}
      <header className="page-head">
        <h1>make a temp acount</h1>
        <p className="lede">atendee or organiser. pick a lane for now.</p>
      </header>

      <ErrorBanner error={error} title="couldnt make the acount" />

      <form className="form section" onSubmit={onSubmit}>
        <Field label="name" hint="optional. we wont judge.">
          <input
            className="input"
            autoComplete="name"
            value={form.name}
            onChange={(e) => set('name', e.target.value)}
          />
        </Field>
        <Field label="email">
          <input
            className="input"
            type="email"
            autoComplete="email"
            required
            value={form.email}
            onChange={(e) => set('email', e.target.value)}
          />
        </Field>
        <Field label="password" hint="6 charactrs minimum.">
          <input
            className="input"
            type="password"
            autoComplete="new-password"
            required
            minLength={6}
            value={form.password}
            onChange={(e) => set('password', e.target.value)}
          />
        </Field>
        <Field label="role">
          <select className="input" value={form.role} onChange={(e) => set('role', e.target.value)}>
            <option value="attendee">attendee</option>
            <option value="organiser">organiser</option>
          </select>
        </Field>
        {form.role === 'organiser' && (
          <Field label="org name">
            <input
              className="input"
              value={form.org_name}
              onChange={(e) => set('org_name', e.target.value)}
              placeholder="my events co"
            />
          </Field>
        )}
        <button className="btn" disabled={busy}>
          {busy && <Spinner />}
          {busy ? 'making it…' : 'make temp acount'}
        </button>
      </form>

      <p className="note">
        not a real signup flow. its a local stand-in for demos and gets replaced by clerk or somthing
        later.
      </p>
      <p className="note">
        alredy have one? <Link to="/login">log in</Link>
      </p>
    </div>
  )
}
