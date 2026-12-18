import assert from 'node:assert/strict'
import test from 'node:test'

import { describeLoadFailure } from '../src/lib/load-failure.ts'

test('a missing record is not reported as a connection problem', () => {
  const failure = describeLoadFailure({ status: 404, hasResponse: true, message: 'Job not found' }, 'job')
  assert.equal(failure.kind, 'missing')
  assert.equal(failure.canRetry, false)
  assert.match(failure.title, /not found/)
  assert.doesNotMatch(`${failure.title} ${failure.detail}`, /connect|once the server/i)
})

test('a refused request shows what the server said', () => {
  const failure = describeLoadFailure({ status: 400, hasResponse: true, message: 'Invalid job id' }, 'job')
  assert.equal(failure.kind, 'refused')
  assert.equal(failure.detail, 'Invalid job id')
  assert.equal(failure.canRetry, false)
})

test('a rate limit can be retried', () => {
  assert.equal(describeLoadFailure({ status: 429, hasResponse: true }, 'result').canRetry, true)
})

test('a server error is retryable and does not blame the connection', () => {
  const failure = describeLoadFailure({ status: 500, hasResponse: true, message: 'An error occurred' }, 'expert')
  assert.equal(failure.kind, 'server')
  assert.equal(failure.canRetry, true)
  assert.match(failure.detail, /log/)
})

test('no response at all is the only case called unreachable', () => {
  for (const error of [{ status: null, hasResponse: false, message: 'No response from server' }, new Error('x'), null]) {
    const failure = describeLoadFailure(error, 'result')
    assert.equal(failure.kind, 'unreachable')
    assert.equal(failure.canRetry, true)
  }
})
