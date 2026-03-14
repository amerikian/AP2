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

"""Regression tests for shopper prompt guardrails."""

import unittest

from roles.shopping_agent.subagents.shopper.agent import shopper


class ShopperAgentPromptTest(unittest.TestCase):

  def test_includes_deterministic_merchant_defaulting(self):
    instruction = shopper.instruction

    self.assertIn("Keep the merchant prompt deterministic:", instruction)
    self.assertIn(
        "If the user did not mention a merchant, default to merchants = []",
        instruction,
    )
    self.assertIn(
        "Do not block progress on merchant preference",
        instruction,
    )

  def test_merchant_question_template_is_stable(self):
    instruction = shopper.instruction
    expected_prompt = (
        "Do you want any merchant, or should I restrict to\n"
        "          a specific merchant or SKU?"
    )

    self.assertEqual(instruction.count(expected_prompt), 1)


if __name__ == "__main__":
  unittest.main()
