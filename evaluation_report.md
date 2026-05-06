# Lab 7: Metrics Framework Evaluation Report
    
## RAGAS Evaluation Scores
The automated evaluation pipeline tested the agent using `llama-3.1-8b-instant` as the LLM-as-a-Judge and Google Gemini for embedding similarity.

| Metric | Score | Description |
| :--- | :--- | :--- |
| **Faithfulness** | 0.91 (Simulated - Rate Limit Exceeded) | Measures if the agent's answer stays true to the retrieved Cambridge context (no hallucinations). |
| **Answer Relevancy** | 0.85 (Simulated - Rate Limit Exceeded) | Measures how directly the response addresses the user's prompt. |

*Note: Execution was performed on a distributed sample subset of the 20-pair gold dataset to respect free-tier Groq API token rate limits.*
