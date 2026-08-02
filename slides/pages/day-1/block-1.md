---
layout: image-right
image: https://cover.sli.dev
transition: slide-left
---

<div class="flex items-center justify-center h-full">
  <div class="text-4xl font-bold text-left">
    Block 1: 
    <br>
    Introduction, Foundation, and Tools 
    <br>
  </div>
</div>

---

## Why Are We Here?

___

**AI is fundamentally changing software engineering**

* Specifically, the "human-compilation" step is changing

* AI capabilities and advancements are pushing engineers to <span v-mark.underline.red>higher order thinking/activities</span> (what code to write vs writing code)

* There are individuals shipping in 2 weeks what would take teams 2 months

* Leading engineering teams are pushing the boundaries of what AI can do — most code is now AI-generated


---

## What Are We Going to Do?

___

**Discerning signal from noise**

* There is a widening AI capability overhang — what AI can deliver vs how it is being used

* There is a massive amount of noise in the space generated from the rush to close it

* There exist systematic approaches to shrink the overhang while keeping control and accountability of the code we ship → “the faster you go, the more you need someone to steer”

* Understand heuristics, thought patterns, and guiding principles – <span v-mark.underline.red> explore and adapt them to our own</span> style of work


---
layout: center
---

## AI is fundamentally changing software

<br>

## From logical verifiable systems → to complex adaptive systems

---

## What This Workshop is Not

___

**Replacing your intuition, skills, and understanding with a <span v-mark.underline.red>magic button</span>**

* <u>Cognitive Surrender</u>: passive usage of coding agents — the AI's output becomes your output

* <u>Vibe coding/engineering</u>: throwing prompts and hoping for correct outputs

* <u>YOLO</u>: letting AI make all decisions

* <u>The magic button</u>: repeatedly/blindly pressing the “fix everything” button — no different than gambling

* <u>AI as an assistant</u>: treating AI as autocomplete or one-off task execution — never building the systems that compound

* <u>Rigid rules</u>: dos and don'ts

---

## What This Workshop Is

___

**Explore the foundations and frontier of software engineering with AI**

* <u>AI as a <span v-mark.underline.red>force multiplier</span> in your work:</u> with control and accountability throughout

* <u>Use AI across the full lifecycle:</u> heavy thinking (planning, architecture), execution (implementation, testing), and review

* <u>Beyond speeding up known tasks:</u> fundamentally change what feels achievable

* <u>Build compounding systems:</u> every PR, rule, and review sharpens the next session

* <u>Engineer the harness:</u> tests, types, linters, review agents that let AI catch its own mistakes

* <u>Systematic approaches that scale:</u> guardrails, thought patterns, guiding principles

* <u>Hands-on with frontier capabilities:</u> orchestration and asynchronous agents

---

## Core Principles: You Are the Author

___

**The Author's Responsibility:** even if AI writes it, you own it.

* <u>Author the system, not just the code:</u> your judgement shapes the rules, harness, constraints, and acceptance criteria the agent operates within

* <u>You make all core decisions:</u> shift human judgement upstream to specs/intent before code is written 

* <u>Remember that you are accountable when it breaks:</u> your name is on it and when it breaks you fix it

* <u>Enforce good and systematic engineering processes:</u> specs, git, tests, types, docs matter more with AI


---
layout: center
---

# Challenge 1: Repo Onboarding [~10 mins]

---

## Project Setup

___

<br>

* Clone repo for initial challenge: 

<br>

**https://github.com/Armada-IQ/tripcentral-ai-training**

<br>

* Set up environment

* Verify/run


---

## Challenge 0: Repo Onboarding

___

**Scenario:** You are being onboarded onto a new project started by another engineer
* The system is semi-functional and has known bugs
* Your job is to get up to speed and get it running

**Task:** Onboard onto the repo and explore agent capabilities to get the system running
  * Identify potential bugs and questions → save to `NOTES.md`
  * Generate a diagram of the data flow
  * Pick one or more Tier 1 Items from FEATURES.md and implement
  * **Stretch:** + prioritized bug fixes you identified


---
layout: center
---

# Agentic Foundations and Tools

---

## A New Layer of Abstraction...

___

* Programming is like a human compilation step:
  * We know what's in our thoughts, we know what we want to see on the screen → we have to take an intermediary step and manually turn it into a formal programming language
  * What if we just provide the thing we want to do and how it should work, and we intervene as necessary to make it happen?

* Computing has always been about helping humanity do things easier (make things possible). 
  * The history of computing has been human contorting ourselves to the machine (while moving up layers of abstraction)
  * AI is moving closer to fulfilling the promise of what computing was meant to be

---

## ...and a Mindset Shift

___

<div class="my-6">
  <div class="flex justify-center items-stretch gap-4">
    <div class="flex-1">
      <div class="px-5 pt-4 pb-3 bg-gray-600 text-white rounded-lg h-full flex flex-col">
        <div class="text-lg font-bold mb-3">Archaic <span class="block text-gray-300 text-xs font-normal mt-0.5">(pre-AI)</span></div>
        <ul class="text-sm space-y-2 list-disc list-outside ml-1 flex-1">
          <li>Code alone for days → submit a PR → wait for review</li>
          <li>Architecture decided <em>as you go</em> — lagging feedback, constant backtracking</li>
          <li>Junior engineers write code, senior/staff architect it</li>
        </ul>
        <p class="text-sm mt-4 pt-3 border-t border-gray-500"><strong>Bottleneck:</strong> typing speed and individual skills</p>
      </div>
    </div>
    <div class="flex-1">
      <div class="px-5 pt-4 pb-3 bg-gray-600 text-white rounded-lg h-full flex flex-col">
        <div class="text-lg font-bold mb-3">Transitory <span class="block text-gray-300 text-xs font-normal mt-0.5">(AI as Assistant)</span></div>
        <ul class="text-sm space-y-2 list-disc list-outside ml-1 flex-1">
          <li>Tab-complete and chat-in-IDE: "I write code, AI suggests"</li>
          <li>Multi-file edits and plan mode keep you in the loop</li>
          <li>Single agent, foreground, synchronous — context is the ceiling</li>
        </ul>
        <p class="text-sm mt-4 pt-3 border-t border-gray-500"><strong>Bottleneck:</strong> getting the right context into the model</p>
      </div>
    </div>
    <div class="flex-1">
      <div class="px-5 pt-4 pb-3 bg-gray-600 text-white rounded-lg h-full flex flex-col">
        <div class="text-lg font-bold mb-3">New Reality <span class="block text-gray-300 text-xs font-normal mt-0.5">(Agentic Engineering)</span></div>
        <ul class="text-sm space-y-2 list-disc list-outside ml-1 flex-1">
          <li>You direct → agents implement → harness verifies → you approve at the system level</li>
          <li>Compounding systems: continously sharpens the next session</li>
          <li>Multi-agent, multi-model, background execution — humans move upstream</li>
        </ul>
        <p class="text-sm mt-4 pt-3 border-t border-gray-500"><strong>Bottleneck:</strong> what to build, which guardrails</p>
      </div>
    </div>
  </div>
</div>

---

## The Changing Role of the Software Engineer

____

* <u>Traditionally:</u> junior engineers write code, execute implementation and Senior/staff do architecture

* <u>Now:</u> It’s not “Can you <span v-mark.underline.red>write this code?”</span> Now the bottleneck is: "Do you know what <span v-mark.underline.red>code to write?"</span> Engineering judgment becomes a differentiator (expanding understanding into product, business, users)

* <u>All engineers must architect well:</u> even at feature scale (architecture/design skills are being pushed down to junior engineers)

* <u>The trajectory:</u> coder → director → orchestrator — your job becomes designing the systems that design the systems



---

## Orchestrator of Agents Embedded Across your Workflows 

___

<br>

<table class="text-sm">
  <thead>
    <tr class="bg-gray-600 text-white">
      <th class="px-3 py-1 text-left">Discover</th>
      <th class="px-3 py-1 text-left">Design</th>
      <th class="px-3 py-1 text-left">Build</th>
      <th class="px-3 py-1 text-left">Deploy</th>
      <th class="px-3 py-1 text-left">Support + Scale</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="px-3 py-1 leading-tight">Explore codebase and history</td>
      <td class="px-3 py-1 leading-tight">Plan a project</td>
      <td class="px-3 py-1 leading-tight">Implement code</td>
      <td class="px-3 py-1 leading-tight">Automate CI/CD</td>
      <td class="px-3 py-1 leading-tight">Debug errors</td>
    </tr>
    <tr>
      <td class="px-3 py-1 leading-tight">Search documentation</td>
      <td class="px-3 py-1 leading-tight">Develop tech specs</td>
      <td class="px-3 py-1 leading-tight">Write and execute tests</td>
      <td class="px-3 py-1 leading-tight">Git support</td>
      <td class="px-3 py-1 leading-tight">Large-scale refactor</td>
    </tr>
    <tr>
      <td class="px-3 py-1 leading-tight">Generate hypothesis and stress test ideas</td>
      <td class="px-3 py-1 leading-tight">Develop diagrams and flows</td>
      <td class="px-3 py-1 leading-tight">Use screenshots to provide design guidance</td>
      <td class="px-3 py-1 leading-tight">Configure environments</td>
      <td class="px-3 py-1 leading-tight">Estimate enhancements + new features</td>
    </tr>
    <tr>
      <td class="px-3 py-1 leading-tight">Rapidly understand unfamiliar code</td>
      <td class="px-3 py-1 leading-tight">Define architecture</td>
      <td class="px-3 py-1 leading-tight">Create commits + PRs</td>
      <td class="px-3 py-1 leading-tight">Manage deployments</td>
      <td class="px-3 py-1 leading-tight">Monitor usage/performance</td>
    </tr>
  </tbody>
</table>

---

## The Harness is the New Interface

___

**Beyond the editor — the environment you build around the agent**

* Coding interface/interaction is changing:
    * <u>Started with:</u> 1 on 1 with auto complete
    * <u>Moved to:</u> 1 on 1 with a single AI agent
    * <u>Currently:</u> 1 to many with many AI agents

* **Harness** = the agent runtime + everything you build around it (rules, MCPs, skills, tests, feedback loops)

* Different harnesses have emerged:
    * [Claude Code](https://www.claude.com/product/claude-code)
    * [Cursor](https://cursor.com)
    * [Codex](https://openai.com/codex/)
    * [Copilot](https://code.visualstudio.com/docs/copilot/overview)
    * many others with different angles...

---

## Core Capabilities in the Harness

___

<br>


<table class="text-sm">
  <thead>
    <tr class="bg-gray-600 text-white">
      <th>Context</th>
      <th>Capability</th>
      <th>Automation/Backpressure</th>
      <th>Orchestration</th>
      <th>Surfaces/Integrations</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>CLAUDE.md / AGENTS.md</td>
      <td>Skills + commands (/)</td>
      <td>Hooks (lifecycle events)</td>
      <td>Plan mode</td>
      <td>Terminal / IDE / Web / Mobile</td>
    </tr>
    <tr>
      <td>Path-scoped Rules</td>
      <td>MCPs</td>
      <td>Permissions & sandboxing</td>
      <td>Subagents (parallel)</td>
      <td>GitHub Actions, Slack, Chrome</td>
    </tr>
    <tr>
      <td>Auto-memory</td>
      <td>Plugins & marketplaces</td>
      <td>Tests / types / linters (external)</td>
      <td>Agent Teams (peer-to-peer)</td>
      <td>Remote control / Channels</td>
    </tr>
    <tr>
      <td>Compaction & context window (/compact, /context)</td>
      <td>Multi-model / effort levels</td>
      <td>Checkpointing (/rewind)</td>
      <td>Background agents (web, routines, /batch)</td>
      <td>Voice dictation</td>
    </tr>
  </tbody>
</table>

---
layout: center
---

# Claude Code - Hands-on Demo [~20 mins]


---

## Hands-on Demo: Tool Tutorial and Tier 1 Features/Fixes

___

**Scenario:** You are being onboarded onto a new project started by another engineer
* The system is semi-functional and has known bugs
* Your job is to get up to speed and implement Tier 1 Features/Fixes

**Task:** Onboard onto the repo and explore agent capabilities to get the system running
  * Explore Claude Code features/capabilities
  * Implement Tier 1 Items from FEATURES.md

---

## Which Model Should You Use?

___

* <u>My "deep thinking" model:</u> Claude Opus 4.7 xhigh: Deep thinking for truly complex problems, slower, can overthink → explore complex ideas and execute on them (flex to max)

* <u>My "quick execution" model:</u> Claude Sonnet 4.6 1M high/xhigh: Fast, practical, powerful, good for simple tasks

* <u>Different models, different perspectives:</u> models are post-trained differently and have meaningfully different dispositions → for architecture exploration or code review, get a second opinion from a different model family ("don't grade your own exam")

* <u>Manage your context window:</u> performance degrades and cost climbs as the window fills ("context rot") → use `/context` to monitor, `/clear` between unrelated tasks, `/compact` mid-session

* <u>Practical Suggestion:</u> try to build familiarity with a model family → you’ll start to understand how they work, how they “think”, what they struggle with, when they’re aligned vs when they start going off the rails




---

## Develop Your Intuition for the Edges

___


**Before stacking harness complexity, build a feel for what AI is good at — and where it struggles**
* <u>The jagged edge of intelligence:</u> models are unpredictably good at some things and bad at others — has AI seen what you're trying to do? (most code online is Python/TypeScript; obscure stacks and proprietary patterns are weak spots)

* <u>This is a skill that compounds:</u> developing intuition takes practice — pay attention to what worked when AI produced great output, and what was missing when it struggled

* <u>Don't stack automation on a noisy base:</u> bad context, vague prompts, or weak feedback loops just amplify the mess in later blocks