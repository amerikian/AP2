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

"""Model configuration helpers for AP2 samples."""

import os


DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"
MODEL_ENV_VAR = "AP2_GEMINI_MODEL"
CATALOG_MODEL_ENV_VAR = "AP2_CATALOG_MODEL"


def gemini_model_name() -> str:
  """Returns the Gemini model name to use for AP2 sample agents.

  The model can be overridden via AP2_GEMINI_MODEL to allow quick
  troubleshooting when quota or model availability differs by account.
  """
  override = os.getenv(MODEL_ENV_VAR, "").strip()
  return override or DEFAULT_GEMINI_MODEL


def catalog_model_name() -> str:
  """Returns model name for merchant catalog generation.

  This can be tuned separately from ADK agent model to reduce rate-limit
  collisions during purchase flows.
  """
  catalog_override = os.getenv(CATALOG_MODEL_ENV_VAR, "").strip()
  if catalog_override:
    return catalog_override
  return gemini_model_name()
