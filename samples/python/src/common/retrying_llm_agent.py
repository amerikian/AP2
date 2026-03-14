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

import asyncio
import logging

from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.llm_agent import LlmAgent
from google.adk.events.event import Event
from typing_extensions import AsyncGenerator, override


logger = logging.getLogger(__name__)


class RetryingLlmAgent(LlmAgent):
  """An LLM agent that surfaces errors to the user and then retries."""

  _DEFAULT_BACKOFF_SECONDS = 1.0
  _MAX_BACKOFF_SECONDS = 8.0

  def __init__(self, *args, max_retries: int = 1, **kwargs):
    super().__init__(*args, **kwargs)
    self._max_retries = max_retries

  def _categorize_error(self, error_text: str) -> str:
    lower_text = error_text.lower()
    if (
        "api key" in lower_text
        or "permission denied" in lower_text
        or "unauth" in lower_text
        or "403" in lower_text
        or "401" in lower_text
    ):
      return "auth"
    if "quota" in lower_text or "rate" in lower_text or "429" in lower_text:
      return "quota"
    if "model" in lower_text and (
        "not found" in lower_text or "not available" in lower_text
    ):
      return "model"
    if (
        "timeout" in lower_text
        or "timed out" in lower_text
        or "connection" in lower_text
        or "dns" in lower_text
    ):
      return "network"
    return "unknown"

  def _category_hint(self, category: str) -> str:
    if category == "auth":
      return (
          " Verify GOOGLE_API_KEY (or GOOGLE_GENAI_USE_VERTEXAI=true with ADC)"
          " and confirm key access to Gemini models."
      )
    if category == "quota":
      return (
          " Gemini API quota/rate limits may be exceeded; wait briefly or"
          " increase quota."
      )
    if category == "model":
      return (
          " Check model availability/permissions for gemini-2.5-flash in your"
          " project/region."
      )
    if category == "network":
      return " Check network/proxy connectivity from the dev container."
    return ""

  def _next_backoff_seconds(self, attempt_number: int) -> float:
    exponential_backoff = self._DEFAULT_BACKOFF_SECONDS * (2 ** (attempt_number - 1))
    return min(self._MAX_BACKOFF_SECONDS, exponential_backoff)

  async def _retry_async(
      self,
      ctx: InvocationContext,
      retries_left: int = 0,
      attempt_number: int = 1,
      last_error_text: str = "",
      last_error_category: str = "unknown",
  ) -> AsyncGenerator[Event, None]:
    if retries_left <= 0:
      category_hint = self._category_hint(last_error_category)
      detailed_tail = ""
      if last_error_text and last_error_category != "unknown":
        detailed_tail = (
            f" Last error: {last_error_text[:220]}."
            f"{category_hint}"
        )
      yield Event(
          author=ctx.agent.name,
          invocation_id=ctx.invocation_id,
          error_message=(
              "Unable to reach Gemini after"
              f" {self._max_retries} attempts. Please try again in a"
              " moment, or start a new session if this keeps happening."
              f"{detailed_tail}"
          ),
      )
    else:
      try:
        async for event in super()._run_async_impl(ctx):
          yield event
      except Exception as e:  # pylint: disable=broad-exception-caught
        error_text = str(e)
        error_category = self._categorize_error(error_text)
        logger.exception(
            "Gemini request failed for agent=%s attempt=%s/%s category=%s",
            ctx.agent.name,
            attempt_number,
            self._max_retries,
            error_category,
        )
        remaining_retries = retries_left - 1
        retry_scheduled = remaining_retries > 0
        backoff_seconds = (
            self._next_backoff_seconds(attempt_number) if retry_scheduled else 0.0
        )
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
                "error": error_text,
                "error_category": error_category,
                "attempt_number": attempt_number,
                "max_attempts": self._max_retries,
                "remaining_retries": remaining_retries,
                "retry_scheduled": retry_scheduled,
                "backoff_seconds": backoff_seconds,
            },
        )
        if retry_scheduled:
          await asyncio.sleep(backoff_seconds)
        async for event in self._retry_async(
            ctx,
            retries_left=remaining_retries,
            attempt_number=attempt_number + 1,
            last_error_text=error_text,
            last_error_category=error_category,
        ):
          yield event

  @override
  async def _run_async_impl(
      self, ctx: InvocationContext
  ) -> AsyncGenerator[Event, None]:
    async for event in self._retry_async(ctx, retries_left=self._max_retries):
      yield event
