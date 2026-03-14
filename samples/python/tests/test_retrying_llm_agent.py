# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for RetryingLlmAgent retry behavior."""

import types
import unittest
from unittest import mock

from common.retrying_llm_agent import RetryingLlmAgent
from google.adk.agents.llm_agent import LlmAgent


class RetryingLlmAgentTest(unittest.IsolatedAsyncioTestCase):

  async def test_retries_once_then_succeeds(self):
    call_count = 0

    async def fake_run(self, ctx):
      nonlocal call_count
      call_count += 1
      if call_count == 1:
        raise RuntimeError("transient")
      yield types.SimpleNamespace(payload="ok")

    ctx = types.SimpleNamespace(
        agent=types.SimpleNamespace(name="test_agent"),
        invocation_id="invocation-1",
    )
    agent = RetryingLlmAgent(
        model="gemini-2.5-flash",
        name="test_agent",
        instruction="test",
        max_retries=2,
    )

    with mock.patch.object(LlmAgent, "_run_async_impl", new=fake_run):
      events = [event async for event in agent._run_async_impl(ctx)]

    self.assertEqual(call_count, 2)
    self.assertEqual(len(events), 2)
    self.assertEqual(
        events[0].error_message,
        "Gemini server error (attempt 1/2). Retrying now... Remaining retries: 1.",
    )
    self.assertEqual(events[1].payload, "ok")

  async def test_exhausted_retries_emits_actionable_error(self):
    async def always_fail(self, ctx):
      raise RuntimeError("persistent")
      yield

    ctx = types.SimpleNamespace(
        agent=types.SimpleNamespace(name="test_agent"),
        invocation_id="invocation-2",
    )
    agent = RetryingLlmAgent(
        model="gemini-2.5-flash",
        name="test_agent",
        instruction="test",
        max_retries=2,
    )

    with mock.patch.object(LlmAgent, "_run_async_impl", new=always_fail):
      events = [event async for event in agent._run_async_impl(ctx)]

    self.assertEqual(len(events), 3)
    self.assertEqual(
        events[-1].error_message,
        "Unable to reach Gemini after 2 attempts. Please try again in a moment,"
        " or start a new session if this keeps happening.",
    )

  async def test_single_attempt_does_not_claim_retry(self):
    async def always_fail(self, ctx):
      raise RuntimeError("persistent")
      yield

    ctx = types.SimpleNamespace(
        agent=types.SimpleNamespace(name="test_agent"),
        invocation_id="invocation-3",
    )
    agent = RetryingLlmAgent(
        model="gemini-2.5-flash",
        name="test_agent",
        instruction="test",
        max_retries=1,
    )

    with mock.patch.object(LlmAgent, "_run_async_impl", new=always_fail):
      events = [event async for event in agent._run_async_impl(ctx)]

    self.assertEqual(len(events), 2)
    self.assertEqual(
        events[0].error_message,
        "Gemini server error (attempt 1/1). No retries remain. Remaining retries: 0.",
    )
    self.assertEqual(events[0].custom_metadata["retry_scheduled"], False)

  async def test_exhausted_retries_adds_quota_guidance_when_detected(self):
    async def always_fail_quota(self, ctx):
      raise RuntimeError("429 quota exceeded")
      yield

    ctx = types.SimpleNamespace(
        agent=types.SimpleNamespace(name="test_agent"),
        invocation_id="invocation-4",
    )
    agent = RetryingLlmAgent(
        model="gemini-2.5-flash",
        name="test_agent",
        instruction="test",
        max_retries=1,
    )

    with mock.patch.object(LlmAgent, "_run_async_impl", new=always_fail_quota):
      events = [event async for event in agent._run_async_impl(ctx)]

    self.assertEqual(len(events), 2)
    self.assertIn("Last error: 429 quota exceeded.", events[-1].error_message)
    self.assertIn("quota/rate limits may be exceeded", events[-1].error_message)


if __name__ == "__main__":
  unittest.main()
