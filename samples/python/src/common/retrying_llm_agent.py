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

"""An LLM agent that surfaces errors to the user and then retries.

This implementation enhances the ADK's LlmAgent by automatically retrying
requests and surfacing errors captured from the LLM.
"""

from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.llm_agent import LlmAgent
from google.adk.events.event import Event
from typing_extensions import AsyncGenerator, override


class RetryingLlmAgent(LlmAgent):
  """An LLM agent that surfaces errors to the user and then retries."""

  def __init__(self, *args, max_retries: int = 1, **kwargs):
    super().__init__(*args, **kwargs)
    self._max_retries = max_retries

  async def _retry_async(
      self,
      ctx: InvocationContext,
      retries_left: int = 0,
      attempt_number: int = 1,
  ) -> AsyncGenerator[Event, None]:
    if retries_left <= 0:
      yield Event(
          author=ctx.agent.name,
          invocation_id=ctx.invocation_id,
          error_message=(
              "Unable to reach Gemini after"
              f" {self._max_retries} attempts. Please try again in a"
              " moment, or start a new session if this keeps happening."
          ),
      )
    else:
      try:
        async for event in super()._run_async_impl(ctx):
          yield event
      except Exception as e:  # pylint: disable=broad-exception-caught
        remaining_retries = retries_left - 1
        retry_scheduled = remaining_retries > 0
        yield Event(
            author=ctx.agent.name,
            invocation_id=ctx.invocation_id,
            error_message=(
                "Gemini server error"
                f" (attempt {attempt_number}/{self._max_retries})."
                + (
                    " Retrying now..."
                    if retry_scheduled
                    else " No retries remain."
                )
                +
                f" Remaining retries: {remaining_retries}."
            ),
            custom_metadata={
                "error": str(e),
                "attempt_number": attempt_number,
                "max_attempts": self._max_retries,
                "remaining_retries": remaining_retries,
                "retry_scheduled": retry_scheduled,
            },
        )
        async for event in self._retry_async(
            ctx,
            retries_left=remaining_retries,
            attempt_number=attempt_number + 1,
        ):
          yield event

  @override
  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    async for event in self._retry_async(ctx, retries_left=self._max_retries):
      yield event
