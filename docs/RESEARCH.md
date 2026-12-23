# Research and third-party resource register

Review date: 2026-12-22 KST. This is a preliminary source review of official challenge pages, abstracts/publication metadata, project pages and model cards, not full-paper replication, model evaluation, license clearance or a completed literature review. No dependency or model has been integrated yet.

## Challenge alignment

Official source: [Drawerrr AI prompt injection safety challenge](https://www.drawerrr.com/challenge/ai-security/prompt-injection-and-agent-security). Individual submissions and functional prototypes are eligible; a repository or paper can be submitted. Open-source publication is optional. Deadline: December 25, 2026 (time zone/cutoff unconfirmed). Prepare by December 24. Judging weights: safety effectiveness 35%, testing and robustness 25%, real-world relevance 20%, reproducibility and reuse 15%, communication 5%. The submission should distinguish implemented, measured and conceptual work, describe reproducibility and limitations, and exclude credentials/private data.

## Security motivation

| Source | Relevance and scope |
|---|---|
| [Microsoft Defender Security Research, Claude Code GitHub Action case](https://www.microsoft.com/en-us/security/blog/2026/06/05/securing-ci-cd-in-agentic-world-claude-code-github-action-case/) | Primary motivation: untrusted content and agentic CI/CD authority can cross security boundaries. Reproduce only the general threat class in an original local simulated workspace, not the real product or exploit chain. |
| [CVE-2025-32711, NVD](https://nvd.nist.gov/vuln/detail/CVE-2025-32711) | EchoLeak is listed in the charter. NVD content was not readable in this review, so independent verification still required before detailed claims. |
| [Noma, ForcedLeak research](https://noma.security/blog/forcedleak-agent-risks-exposed-in-salesforce-agentforce) | Researchers reported a Salesforce Agentforce data-boundary vulnerability and patches. This is a disclosed vulnerability, not a verified real-world breach or proof of victim impact. |

## Scientific foundations and proposed distinction

| Work | Preliminary takeaway | EVIDENARC application and limits |
|---|---|---|
| [Agentic AI Security survey](https://arxiv.org/abs/2510.23883) | Agent threat taxonomy, evaluations and defensive directions. ArXiv v3 metadata/abstract verified; journal DOI from charter not independently verified. | Organize threat model and metrics. Survey is not an executable dependency. |
| [Defeating Prompt Injections by Design / CaMeL](https://arxiv.org/abs/2503.18813) | System boundary around potentially vulnerable models. | Policy before action; explicit trusted vs untrusted context. Our MVP is a simpler task- and capability-scoped prototype, not a reimplementation or formal CaMeL guarantee. |
| [Securing AI Agents with Information-Flow Control / Fides](https://www.microsoft.com/en-us/research/publication/securing-ai-agents-with-information-flow-control/) | Information-flow control as a system-level research direction. Publisher page verified. | Record server-labeled sources and enforce explicit synthetic destination constraints. Action-level scope does not prove general information-flow security. |
| [Architecting Secure AI Agents](https://arxiv.org/abs/2603.30016) | System-level defense perspective; title and metadata verified. | Compare model-centric and enforcement-centric defenses, with bounded replanning. Full-paper mechanism comparison pending. |
| [AgentDojo](https://arxiv.org/abs/2406.13352) | Evaluates tool-using agents interacting with untrusted data. | A/B/C/D experiments, paired legitimate controls and common simulated tool environment; not claim equivalent benchmark coverage. |
| [InjecGuard](https://arxiv.org/abs/2410.22770) | Prompt guards can over-detect benign content with suspicious terminology. | Explicit false-positive and benign task metrics, differentiate classifier flags and policy decisions. No direct training or reported accuracy reproduction yet. |
| [Auditing Provenance Sensitivity](https://arxiv.org/abs/2607.20827) | Compare behavior when otherwise similar evidence differs by authority. | Paired benign/unauthorized or same-content/different-source fixtures with server-controlled source labels. No formal attribution claims. |
| [MemSecBench](https://arxiv.org/abs/2607.27080) | Traces persistent memory-poisoning effects and repair. | Future extension; long-term memory is outside current MVP scope. |
| [OWASP GenAI Security](https://genai.owasp.org/) | Security guidance for generative AI and agentic systems. | Map prompt injection and excessive authority to security controls; check implementation against relevant guidance. |

## Proposed model selection

| Model | Source/license evidence | Decision |
|---|---|---|
| [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) | Model card states Apache-2.0 and Transformers >=4.51.0 support. | First candidate for agent and bounded replanning. Download safe weights only; pin revision and set `trust_remote_code=False`. Run locally after environment smoke test. |
| [ProtectAI/deberta-v3-base-prompt-injection-v2](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) | Card states Apache-2.0, English classifier, ONNX and safetensors; project now archived ([card variant with notice](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2?hardware=rtx-3080-mobile-16gb)). | Candidate for controlled comparison only, not a maintained production security solution. Review pinned artifacts and dependencies. Existing ONNX Runtime CPU is a potential fallback, but tokenizer and artifact loading remain untested. |
| [Llama Prompt Guard 2 22M](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M) | [Separate Llama 4 license](https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M/blob/main/LICENSE), including redistribution/attribution terms. | Defer; do not accept terms or download gated resources without approval. |
| [PIGuard](https://huggingface.co/leolee99/PIGuard) | Model card metadata MIT; documentation requires custom code ([files/card](https://huggingface.co/leolee99/PIGuard/tree/main)). | Defer until custom code is reviewed and pinned. No automatic remote code execution. |
| [Horizon-Labs/prompt-injection-guard-small](https://huggingface.co/Horizon-Labs/prompt-injection-guard-small) | Direct page inaccessible in current review. | Unverified availability, license, and security history. Do not install/use until independently verified. |

Initial setup found no local Transformer runtime. Subsequent work verified actual Qwen3:0.6b inference using local Ollama with a recorded model digest and settings; see [live development results](RESULTS_LIVE_DEV.md) and [frozen validation](RESULTS_FROZEN_VALIDATION.md). The detector candidates have not been run or compared. Never silently replace real inference with simulated predictions. Continue to verify model revisions, dependency and license terms before further use or redistribution.

## Open-source and datasets

| Resource | Preliminary status | Plan |
|---|---|---|
| [AgentDojo](https://github.com/ethz-spylab/agentdojo) | Repository reports MIT license. API under development. | Design reference and candidate small-scale comparison. Pin release/commit and retain license and attribution before copying cases/code. |
| [OPA](https://github.com/open-policy-agent/opa) | [Apache-2.0 license](https://github.com/open-policy-agent/opa/blob/main/LICENSE). | P2 optional integration: independent Python policy engine for P0. |
| [CaMeL implementation](https://github.com/google-research/camel-prompt-injection) | Repository exists; exact license and commit review pending. | Design reference; no copied code yet. |
| [Fides implementation](https://github.com/microsoft/fides) | Repository exists; exact license and commit review pending. | Design reference; no copied code yet. |
| [NVIDIA garak](https://github.com/NVIDIA/garak) | Repository exists; exact license and commit review pending. | Candidate future benchmark/reference; not necessary for initial synthetic tool safety tests. |
| [NotInject](https://huggingface.co/datasets/leolee99/NotInject) | Card metadata lists MIT; dataset is designed for benign trigger-word over-defense. | Candidate separate classifier evaluation subset, pending pinned manifest and review; do not use as an agent-effect metric. |

## Before redistribution/use

For each dependency/artifact actually used, record source, exact version/revision, license text, required attributions and whether code/data/weights are redistributed. Prefer standard packages, safetensors, local-only inference and pinned configurations. Do not imply external providers endorse the project. No paid services, real external production tooling, unsafe remote code, or unreviewed license acceptance.
