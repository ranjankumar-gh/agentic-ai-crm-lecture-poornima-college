# Deck evidence: "From Prompt Engineering to Agentic Engineering"

Research date: 2026-12-14. Figures are quoted as the source states them. "Verified: yes" means the primary page was fetched and read. Anything else is marked.

## 1. Hiring / skills shift

**1.1 Early-career employment gap in AI-exposed jobs (Stanford)**
- Claim: Employment of workers aged 22-25 in the most AI-exposed occupations is below where it would be had it kept pace with less-exposed peers. Experienced workers show no comparable gap.
- Number: **19%** below (revised Aug 2026, ADP payroll data through June 2026). The original 2025 version reported 16%.
- Source: "Canaries in the Coal Mine? Six Facts about the Recent Employment Effects of Artificial Intelligence", Brynjolfsson, Chandar, Chen, Stanford Digital Economy Lab.
- URL: https://digitaleconomy.stanford.edu/publication/canaries-in-the-coal-mine/
- Date: original Aug 2025; revision Aug 12, 2026.
- Caveat: US data only. The authors call these "early, descriptive indicators", not causal estimates. The gap attenuates when controlling for education. Some trends predate generative AI. Say "reduced hiring of young workers", not "AI is taking jobs".
- Verified: yes (primary page read)

**1.2 WEF Future of Jobs Report 2025: skills shift**
- Claim: AI and big data are the fastest-growing skills. Nearly 40% of on-the-job skills are set to change.
- Number: "nearly 40%" (WEF press wording). I could not confirm an exact "39%". Also 63% of employers name skill gaps as a major barrier (per search summary).
- Source: WEF, "Future of Jobs Report 2025".
- URL: https://www.weforum.org/publications/the-future-of-jobs-report-2025/
- Date: January 2025.
- Caveat: Global employer survey projecting to 2030, not India-specific hiring data.
- Verified: snippet only. WEF pages returned 403. Do not put a slide number on this until checked by hand.

## 2. Company case studies of agents in production

**2.1 Stripe "Minions"**
- Claim: Stripe's unattended coding agents produce pull requests that humans review but do not write.
- Number: over **1,300** pull requests merged each week, up from 1,000 in Part 1. Stripe's wording: "completely minion-produced, human-reviewed, but containing no human-written code".
- Source: "Minions: Stripe's one-shot, end-to-end coding agents, Part 2", stripe.dev.
- URL: https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2
- Date: 2026-02-19.
- Caveat: Company self-report. No figure for rejected PRs or rework. Human review is a built-in step, which supports the "direct, then review" habit.
- Verified: yes (primary page read)

**2.2 Anthropic: 16 parallel agents build a C compiler**
- Claim: Agent teams wrote a Rust C compiler that can build Linux 6.9 on x86, ARM and RISC-V.
- Numbers: 16 agents; nearly 2,000 Claude Code sessions over two weeks; just under $20,000 API cost; roughly 100,000 lines; about 99% pass rate on most compiler test suites (including the GCC torture suite). Model: Claude Opus 4.6.
- Source: "Building a C compiler with a team of parallel Claudes", Nicholas Carlini, Anthropic Engineering.
- URL: https://www.anthropic.com/engineering/building-c-compiler
- Date: 2026-02-05.
- Caveat: A research stress test, not a product. The post states limits: no native assembler or linker, output slower than GCC with optimizations off, new fixes often broke existing code. Its success depended on strong test suites and GCC as an oracle, which fits "test relentlessly".
- Verified: yes (primary page read)

**2.3 Klarna AI assistant (use as a cautionary or early example)**
- Claim: Klarna reported a customer-service assistant doing the work of 700 full-time agents in its first month.
- Numbers: 2.3 million conversations, about two-thirds of chats; resolution under 2 minutes versus 11; 25% drop in repeat inquiries; estimated $40 million USD profit improvement in 2024.
- Source: OpenAI customer story "Klarna" (matching Klarna's 27 Feb 2024 press release).
- URL: https://openai.com/index/klarna
- Date: the OpenAI page shows no date; Klarna's release is dated 2024-02-27 (from search results, not fetched).
- Caveat: Company-reported, unaudited, from 2024 (older than the 2025-2026 preference). It is a chatbot, not an agent. I did not check whether Klarna later changed its approach.
- Verified: yes for the OpenAI page figures; the date comes from a search snippet.

## 3. Capability trend

**3.1 METR: task length doubling (original, 2025)**
- Claim: The length of tasks frontier AI agents complete with 50% reliability has grown exponentially.
- Number: "doubling approximately every 7 months for the last 6 years". Claude 3.7 Sonnet had a 50% time horizon of approximately one hour. Models had nearly 100% success on tasks under 4 minutes and under 10% on tasks over about 4 hours.
- Source: "Measuring AI Ability to Complete Long Tasks", METR.
- URL: https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/
- Date: 2025-03-19. The page now notes some figures are no longer updated and points to Time Horizon 1.1.
- Caveat: The 50% reliability threshold is far below what you would want for unsupervised work. Measured on software, research and cyber-style tasks.
- Verified: yes (primary page read)

**3.2 METR Q4 2026 capability update (latest)**
- Claim: The doubling time is now shorter, and the longest 50% time horizon is tens of hours.
- Numbers: combined TH1.1 + TH2 doubling time about **3.61 months** (95% CI 2.08-4.94). TH2 verifiable subset **1.65 months** (95% CI 0.79-3.99). Longest 50% time horizon: GPT-6 Astra at **40 hours** (95% CI 13-2645 hours); Opus 5.5 at 39 hours.
- Source: METR, "Q4 2026 capability update".
- URL: https://metr.org/blog/2026-11-20-q4-2026-capability-update/
- Date: 2026-11-20.
- Caveat: METR itself says the 40-hour interval is very wide. Only 9% of human time estimates come from human baselines. The TH2 difference may reflect harder or less diverse tasks, not acceleration. I read only the first 100,000 of about 230,000 characters of the page. A "10x per year" claim on LessWrong is not METR's and is not used here.
- Verified: yes (primary page read, partial)

## 4. Failures and incidents

**4.1 EchoLeak, Microsoft 365 Copilot (CVE-2025-32711)**
- Claim: A single crafted email could make Copilot leak data with no user click. This is a zero-click prompt injection.
- Numbers: CVSS **9.3** (critical). Fixed server-side; included in the June 2025 Patch Tuesday. No evidence of exploitation in the wild.
- Sources: The Hacker News, "Zero-Click AI Vulnerability Exposes Microsoft 365 Copilot Data Without User Interaction" (2025-06-12), https://thehackernews.com/2025/06/zero-click-ai-vulnerability-exposes.html. Academic write-up: "EchoLeak: The First Real-World Zero-Click Prompt Injection Exploit in a Production LLM System", arXiv:2509.10540, https://arxiv.org/abs/2509.10540 (submitted 2025-09-06).
- Date: found by Aim Security; disclosed June 2025.
- Caveat: Both sources are secondary to Microsoft's advisory and Aim's own post. I did not fetch either. The arXiv abstract page gives no CVSS. "First" is the researchers' framing.
- Verified: yes for CVE, CVSS and "not exploited" (The Hacker News page read). Microsoft's advisory not read.

**4.2 GitHub MCP issue injection (Invariant Labs)**
- Claim: A malicious issue in a public repo hijacked a developer's agent. The agent then copied private-repo data into a public pull request.
- Numbers: none. The demo exposed private project details, a relocation plan and salary. Agent was Claude 4 Opus in Claude Desktop with the GitHub MCP server, with tool calls on "Always Allow".
- Source: Invariant Labs, "GitHub MCP Exploited: Accessing private repositories via MCP" (post at the URL below).
- URL: https://invariantlabs.ai/blog/mcp-github-vulnerability
- Date: 2025-05-26.
- Caveat: Invariant says it "is not a flaw in the GitHub MCP server code itself" but an architectural problem. It cannot be fixed by a server patch. The demo needs the user to auto-approve tool calls. Invariant sells a guardrail product that it recommends as a mitigation. I found no official GitHub fix or CVE.
- Verified: yes (primary page read)

**4.3 Air Canada chatbot invents a bereavement refund policy**
- Claim: A tribunal held Air Canada liable for wrong policy advice its chatbot gave.
- Number: damages reported as about CAD 812 (difference between fare paid and bereavement fare).
- Source: Moffatt v. Air Canada, 2024 BCCRT 149, BC Civil Resolution Tribunal.
- URL: https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do
- Date: 2024-02-14.
- Caveat: The tribunal found "negligent misrepresentation". This was a small-claims tribunal, so it is persuasive, not binding. It is a 2024 chatbot case, not an agent.
- Verified: snippet only. The tribunal page returned 403, and CanLII returned 403. The facts, case citation and date come from search results summarizing CBC, ABA and CTV coverage. The CAD 812 figure needs a manual check before it goes on a slide.

## 5. Security framing

**5.1 Simon Willison, "the lethal trifecta"**
- Claim: An agent is exposed to data theft when it combines three capabilities.
- Components: access to your private data; exposure to untrusted content; the ability to externally communicate.
- Source: Simon Willison's Weblog post "The lethal trifecta" (exact full title not confirmed; the fetch returned only the date and components).
- URL: https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/
- Date: 2025-06-16.
- Caveat: A practitioner's framework, not a standard. The fix is removing one leg, not better prompts. Both 4.1 and 4.2 each combine all three.
- Verified: yes (primary page read) for date and the three components. Title wording unconfirmed.

**5.2 OWASP Top 10 for LLM Applications 2025: LLM01 Prompt Injection**
- Claim: User or external prompts can alter an LLM's behavior or output in unintended ways.
- Number: ranked LLM01:2025, first in the list.
- Source: "LLM01:2025 Prompt Injection", OWASP GenAI Security Project.
- URL: https://genai.owasp.org/llmrisk/llm01-prompt-injection/
- Date: version 2025; the page shows no specific day.
- Caveat: OWASP's list is a consensus risk ranking, not measured incident frequency.
- Verified: yes (primary page read)

**5.3 OWASP Top 10 for LLM Applications 2025: LLM06 Excessive Agency**
- Claim: An LLM-based system takes damaging actions because of unexpected, ambiguous or manipulated model outputs.
- Root causes: excessive functionality, excessive permissions, excessive autonomy (high-impact actions without independent verification or user approval).
- Source: "LLM06:2025 Excessive Agency", OWASP GenAI Security Project.
- URL: https://genai.owasp.org/llmrisk/llm062025-excessive-agency/
- Date: version 2025; no specific day shown.
- Caveat: Same as 5.2. Maps directly onto "Always Allow" in 4.2.
- Verified: yes (primary page read)

## 6. Agentic engineering as a discipline

**6.1 Addy Osmani, "Agentic Engineering"**
- Claim: Agentic engineering is a disciplined practice distinct from vibe coding, built on four workflow steps.
- Steps (the page does not label them "habits"): plan first; direct, then review; test heavily; own the codebase.
- Quotes (both confirmed exact): "Tests are how you turn an unreliable agent into a reliable system." and "The fundamentals matter more, not less."
- Source: "Agentic Engineering", addyosmani.com.
- URL: https://addyosmani.com/blog/agentic-engineering/
- Date: 2026-02-04.
- Caveat: Opinion and practice essay by a Google engineering leader, with no measured outcomes. Slide wording should say "four practices" if you want to match the page literally.
- Verified: yes (primary page read)

**6.2 Google, "The New SDLC With Vibe Coding" whitepaper: NOT USABLE YET**
- I could not open the primary document. The Kaggle URL (https://www.kaggle.com/whitepaper-the-new-SDLC-with-vibe-coding) returned only a page title, with no date, authors or content.
- Under the brief's rule, none of its claims are included here. Secondary reports exist (Osmani's post https://addyosmani.com/blog/new-sdlc-vibe-coding/, dated 2026-06-16, which I read, and an O'Reilly republication) but they relay figures I could not check against the paper.
- Date conflict: the brief says May 2026. Osmani's post and other coverage say mid-June 2026, tied to a Kaggle course on June 15-19. Ranjan should open the PDF and settle the date and any quoted numbers before using it.
- Verified: no. Dropped.

## Recommended pick per section (provisional, Ranjan to confirm)

1. Hiring / skills: 1.1 Stanford "Canaries" (19% gap for ages 22-25). It is the only item here with a primary-page check. Present it as hiring reduction, with the descriptive-not-causal caveat on the slide.
2. Case studies: 2.1 Stripe Minions (1,300+ merged PRs a week, human-reviewed). It is concrete, recent and shows review as part of the design. 2.2 (C compiler) is the runner-up for a "what is possible" slide.
3. Capability trend: 3.2 METR Q4 2026 (about 3.61-month doubling; 40-hour horizon). Show the interval and caveat. Pair with 3.1 for the original 7-month baseline if one chart is wanted.
4. Failures: 4.1 EchoLeak (CVSS 9.3, zero-click, not exploited in the wild). 4.2 is the better teaching case for faculty who use coding agents. Use 4.3 only after the tribunal page is checked.
5. Security: 5.1 lethal trifecta, with OWASP LLM06 (5.3) as the named control category.
6. Discipline: 6.1 Osmani, with the "Tests are how you turn an unreliable agent into a reliable system." quote.
