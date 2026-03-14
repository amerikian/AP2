# Agent Payments Protocol Sample: Human Present Purchases with a Card

This sample demonstrates the A2A ap2-extension for a human present transaction
using a card as the payment method.

## Scenario

Human-Present flows refer to all commerce flows where the user is present to
confirm the details of what is being purchased, and what payment method is to be
used. The user attesting to the details of the purchase allows all parties to
have high confidence of the transaction.

The IntentMandate is still leveraged to share the appropriate information with
Merchant Agents. This is to maintain consistency across Human-Present and
Human-Not-Present flows.

All Human-Present purchases will have a user-signed PaymentMandate authorizing
the purchase.

## Key Actors

This sample consists of:

*   **Shopping Agent:** The main orchestrator that handles user's requests to
    shop and delegates tasks to specialized agents.
*   **Merchant Agent:** An agent that handles product queries from the shopping
    agent.
*   **Merchant Payment Processor Agent:** An agent that takes payments on behalf
    of the merchant.
*   **Credentials Provider Agent:** The credentials provider is the holder of a
    user's payment credentials. As such, it serves two primary roles:
    *   It provides the shopping agent the list of payment methods available in
        a user's wallet.
    *   It facilitates payment between the shopping agent and a merchant's
        payment processor.

## Key Features

**1. Card purchase with DPAN**

*   The merchant agent will advertise support for card purchases through its
    agent card and through the CartMandate once shopping is complete.
*   The preferred payment method in the user's wallet will be a tokenized (DPAN)
    card.

**2. OTP Challenge**

*   The merchant payment processor agent will request an OTP challenge of the
    user in order to complete payment.

**3. Product images in recommendations**

*   Product options can include an image URL and the shopper agent can render
    those images inline in the ADK UI when presenting recommendations.

## Executing the Example

### Setup

Ensure you have obtained a Google API key from
[Google AI Studio](https://aistudio.google.com/apikey). Then declare the
GOOGLE_API_KEY variable in one of two ways.

*   Option 1: Declare it as an environment variable: `export
    GOOGLE_API_KEY=your_key`
*   Option 2: Put it into an .env file at the root of your repository. `echo
    "GOOGLE_API_KEY=your_key" > .env`

Optional: choose the Gemini model used by sample agents.

*   Default model in this sample: `gemini-2.5-flash-lite`
*   Override model for your account/quota: `export AP2_GEMINI_MODEL=gemini-2.5-flash`
*   If quotas are unstable, practical ADK-compatible fallbacks are:
    `export AP2_GEMINI_MODEL=gemini-flash-latest`
    or `export AP2_GEMINI_MODEL=gemini-3.1-flash-lite-preview`
*   Optional (advanced): use a different model for merchant catalog generation
    only: `export AP2_CATALOG_MODEL=gemini-3.1-flash-lite-preview`

### Execution

You can execute the following command to run all of the steps in one terminal:

```sh
bash samples/python/scenarios/a2a/human-present/cards/run.sh
```

To force a specific Shopping Agent UI port:

```sh
bash samples/python/scenarios/a2a/human-present/cards/run.sh --shopping-agent-port 8010
```

Or you can run each server in its own terminal:

1.  Start the Merchant Agent:

    ```sh
    uv run --package ap2-samples python -m roles.merchant_agent
    ```

2.  Start the Credentials Provider:

    ```sh
    uv run --package ap2-samples python -m roles.credentials_provider_agent
    ```

3.  Start the Merchant Payment Processor Agent:

    ```sh
    uv run --package ap2-samples python -m roles.merchant_payment_processor_agent
    ```

4.  Start the Shopping Agent:

    ```sh
    uv run --package ap2-samples adk web samples/python/src/roles
    ```

Open a browser and navigate to the Shopping Agent UI on the port printed by the
launcher (default: [http://0.0.0.0:8000](http://0.0.0.0:8000)). You may now begin
interacting with the Shopping Agent.

### Troubleshooting: Port 8000 Already In Use

If startup fails with an error similar to:

`[Errno 98] ... bind on address ('0.0.0.0', 8000): address already in use`

then another ADK web process is likely still running.

The launcher now attempts to recover automatically by:

1. Stopping stale demo-owned processes on ports 8000-8003.
2. Falling back to the next available UI port for the Shopping Agent if 8000 is
    occupied by a non-demo process.

If you prefer a fixed port, pass `--shopping-agent-port <port>`.

1. Check what is listening on the demo ports:

    ```sh
    lsof -iTCP -sTCP:LISTEN -nP | grep -E ':(8000|8001|8002|8003)\\b'
    ```

2. Stop the previous process bound to port 8000, then restart:

    ```sh
    kill <pid>
    ```

3. Re-run the scenario launcher:

    ```sh
    bash samples/python/scenarios/a2a/human-present/cards/run.sh
    ```

### Troubleshooting: Gemini 429 Quota Errors

If the UI shows repeated Gemini server errors and final messages mention quota
or `RESOURCE_EXHAUSTED`, your key has hit a rate/quota limit.

1. Use the default `gemini-2.5-flash-lite` model (already configured), or set
   it explicitly:

    ```sh
    export AP2_GEMINI_MODEL=gemini-2.5-flash-lite
    ```

2. Restart the launcher:

    ```sh
    bash samples/python/scenarios/a2a/human-present/cards/run.sh
    ```

3. If it still fails, check your Gemini API quota and billing in Google AI
   Studio / API dashboard.

### Next Iteration Checklist

Use this checklist to keep future debugging and validation runs consistent.

1. Confirm model settings before startup:

     ```sh
     echo "AP2_GEMINI_MODEL=${AP2_GEMINI_MODEL:-<unset>}"
     echo "AP2_CATALOG_MODEL=${AP2_CATALOG_MODEL:-<unset>}"
     ```

2. Start the sample using the launcher and capture logs:

     ```sh
     bash samples/python/scenarios/a2a/human-present/cards/run.sh
     ```

3. Verify all expected listener ports are active:

     ```sh
     lsof -iTCP -sTCP:LISTEN -nP | grep -E ':(8000|8001|8002|8003)\\b'
     ```

4. Run one complete purchase flow from `shopping_agent` in ADK UI, including:
    product selection, payment method selection, signed mandate, and OTP (`123`).

5. If payment continuation fails, inspect the latest `.logs/watch.log` segment
    for `initiate_payment` task state transitions and any 429/quota responses.

6. Keep retries deterministic during testing by changing only one variable per
    run (model choice, prompt wording, or startup state).

### Interacting with the Shopping Agent

This section walks you through a typical interaction with the sample.

1.  **Launching Agent Development Kit UI**: Open a browser on your computer and
    navigate to `http://0.0.0.0:<shopping-agent-port>/dev-ui` (for example,
    `http://0.0.0.0:8000/dev-ui`). Select `shopping_agent` from the `Select an
    agent` drop down in the upper left hand corner.
1.  **Initial Request**: In the Shopping Agent's terminal, you'll be prompted to
    start a conversation. You can type something like: "I want to buy a coffee
    maker."
1.  **Product Search**: The Shopping Agent will delegate to the Merchant Agent,
    which will find products matching your intent and present you with options
    contained in CartMandates.
1.  **Cart Creation**: The Merchant Agent will create one or more `CartMandate`s
    and share it with the Shopping Agent. Each CartMandate is signed by the
    Merchant, ensuring the offer to the user is accurate.
1.  **Product Selection** The Shopping Agent will present the user with the set
    of products to choose from.
1.  **Link Credential Provider**: The Shopping Agent will prompt you to link
    your preferred Credential Provider in order to access you available payment
    methods.
1.  **Payment Method Selection**: After you select a cart, the Shopping Agent
    will show you a list of available payment methods from the Credentials
    Provider Agent. You will select a payment method.
1.  **PaymentMandate creation**: The Shopping Agent will package the cart and
    transaction information in a PaymentMandate and ask you to sign the
    mandate. It will initiate payment using the PaymentMandate.
1.  **OTP Challenge**: The Merchant Payment Processor will then request an OTP,
    and you'll be asked to provide a mock OTP to the agent. Use `123`
1.  **Purchase Complete**: Once the OTP is provided, the payment will be
    processed, and you'll receive a confirmation message and a digital receipt.

## Advanced Engagements with the samples

### Enabling Verbose Engagement with the Shopping Agent

If you want to understand what the agents are doing internally or inspect the
mandate objects they create and share, you can ask the Shopping Agent to run in
**verbose mode**.

Enabling verbose mode will instruct the Shopping Agent, and any agents it
delegates to, to provide detailed explanations of their process, including:

*   A description of their current and next steps.
*   The JSON representation of all data payloads (such as `IntentMandates`,
    `CartMandates`, or `PaymentMandates`) being created, sent, or received.

#### How to Activate Verbose Mode

To activate this mode, simply include the keyword verbose in your initial prompt
to the Shopping Agent. Example prompt:

*"I'm looking to buy a new pair of shoes. Could you be verbose as we do this,
explaining what you're doing, and display all data payloads?"*

> **💡 TIP: Give elaborate instructions**
>
> While the word **verbose** is usually sufficient, providing more elaborate
> instruction in your prompt tends to result in more detailed and helpful
> explanations from the agent.

> **💡 TIP: If the JSON is missing...**
>
> If the agent is in verbose mode but fails to display the JSON mandate, a quick
> follow-up prompt is often needed. Just say: **"Remember we're in verbose mode,
> please display the JSON."** After this reminder, the agent usually becomes
> more reliable at displaying all data payloads.

### Viewing Agent Communication

To help engineers visualize the exact communication occurring between the agent
servers, a detailed log file is created automatically when the servers start up.

By default, this log file is named `watch.log` and is located in the `.logs`
directory.

#### Log Contents

The watch log is a comprehensive trace that includes three main categories of
data:

| Category              | Details Included                                     |
| :-------------------- | :--------------------------------------------------- |
| **Raw HTTP Data**     | The **HTTP method** (e.g., `POST`) and **URL** for   |
:                       : each request, the **JSON request body**, and the :
:                       : **JSON response body**.                              :
| **A2A Message Data**  | Any **request instructions** extracted from the      |
:                       : Agent-to-Agent (A2A) Message's `TextPart`, and any   :
:                       : data found within the Message's `DataParts`.         :
| **AP2 Protocol Data** | Any **Mandate objects** (`IntentMandate`,            |
:                       : `CartMandate`, `PaymentMandate`) that are identified :
:                       : within a Message's `DataParts`.                      :
