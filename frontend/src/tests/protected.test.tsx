import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, expect, test } from 'vitest'
import Protected from '../components/Protected'
import { useAuth, type User } from '../lib/store'

afterEach(cleanup)

const user = (permissions: string[]): User => ({
  id: '1', email: 'a@example.com', full_name: 'A', role: 'auditor',
  permissions, is_active: true, created_at: '',
})

const show = () =>
  render(
    <MemoryRouter initialEntries={['/secret']}>
      <Routes>
        <Route path="/login" element={<p>login page</p>} />
        <Route path="/secret" element={<Protected permission="users:view"><p>secret</p></Protected>} />
      </Routes>
    </MemoryRouter>,
  )

test('anonymous visitors are sent to login', () => {
  useAuth.setState({ status: 'anonymous', user: null })
  show()
  expect(screen.getByText('login page')).toBeTruthy()
})

test('a missing permission blocks the page', () => {
  useAuth.setState({ status: 'authenticated', user: user([]) })
  show()
  expect(screen.queryByText('secret')).toBeNull()
  expect(screen.getByRole('alert')).toBeTruthy()
})

test('the permission grants access', () => {
  useAuth.setState({ status: 'authenticated', user: user(['users:view']) })
  show()
  expect(screen.getByText('secret')).toBeTruthy()
})
