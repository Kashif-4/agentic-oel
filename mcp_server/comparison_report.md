# Task 3: Technical Comparison - Model Context Protocol (MCP)

## 1. Why MCP is Needed in Production Systems
In modern AI production systems, agents often need to interact with a vast array of proprietary tools, databases, and APIs. Direct tool invocation becomes unmanageable as the number of integrations grows. MCP provides a standardized, secure, and modular way for models to discover and interact with external contexts without requiring complex custom glue code for every new tool.

## 2. Key Differences in Tool Exposure

| Feature | Direct Tool Invocation | LangGraph Orchestration | MCP-based Modular Exposure |
| :--- | :--- | :--- | :--- |
| **Coupling** | Extremely Tight | Moderate (within graph) | Loose (Standalone) |
| **Discovery** | Hardcoded | State-defined | Protocol-based Discovery |
| **Portability** | Low (code-specific) | Medium (framework-specific) | High (Client-Agnostic) |
| **Transport** | Memory/Function Calls | Internal State | RPC (stdio/http/sse) |

## 3. How MCP Improves System Architecture

### Security
MCP acts as a security boundary. Tools are executed within their own server context, and the model only interacts via a strictly defined protocol. This prevents the primary agent from having direct access to sensitive infrastructure credentials or logic.

### Scalability
By decoupling the "Reasoning Model" (Client) from the "Capability Server" (MCP Server), systems can scale independently. Multiple specialized MCP servers can be added or updated without redeploying the core agent orchestration logic.

### System Abstraction
MCP provides a clean abstraction layer. The model doesn't need to know *how* a tool works (data storage, SDKs, etc.), only *what* it does and its input/output schema. This allows for seamless transitions between different backend implementations (e.g., swapping a local calculator for a cloud-based mathematical engine).

### Separation of Concerns
The model handles the **Cognitive Layer** (what tool to use), while the MCP server handles the **Execution Layer** (how to perform the action). This architectural split ensures cleaner codebases and easier maintenance.
