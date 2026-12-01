# AI Mode residue query patterns (BG / EN / RU)

Paste-ready regex for isolating the conversational residue that AI Mode / AI
Overviews sessions leave in the GSC Performance report as ordinary query rows:
answer artifacts ("yes go on"), clarifying follow-ups, and whole pasted prompts.

All patterns are RE2 (the flavor GSC Custom regex and the Search Analytics API
`includingRegex` operator both use). Prefix `(?i)` for case-insensitive. These are
a **prefilter that builds a candidate set, never a verdict** - single common tokens
(more / още / ещё) fire on real short queries, so precision comes from the
multi-word phrases and the imperative-at-start anchors, not the bare words.

## Tier 1 - high precision (safe for server-side `--filter includingRegex`)

Multi-word continuations, confirmations and imperative prompt openers. These
strings almost never appeared in GSC before AI Overviews, so a match is a strong
AI-Mode-residue signal with few false positives.

```
(?i)(^(write|draft|generate|summari[sz]e|explain|act as|rewrite|translate|compare|give me|make me|list all|create a)\b|\b(yes go on|go on please|sounds good|show me more|tell me more|any other options|what else can|and then what|continue please|more examples|give me more)\b|^(напиши|състави|обясни|резюмирай|генерирай|направи ми|дай ми|сравни|преведи|изброй)\b|\b(покажи още|разкажи още|други варианти|какво още|а след това|продължи с)\b|^(напиши|составь|объясни|резюмируй|сгенерируй|сделай мне|дай мне|сравни|переведи|перечисли)\b|\b(покажи ещё|расскажи ещё|другие варианты|что ещё|а дальше|продолжай с)\b)
```

## Tier 2 - noisy (client-side only, treat as weak candidates)

Bare confirmations/greetings/follow-ups. High recall, low precision - never
filter server-side on these alone; collect, then let Tier 3 (model/Claude) judge.

- EN: `^(yes|ok|okay|sure|thanks|thank you|hi|hello|hey|more|continue|next|nope|no)$`
- BG: `^(да|добре|ок|благодаря|здравей|здрасти|още|продължи|не)$`
- RU: `^(да|хорошо|ок|спасибо|привет|здравствуй|ещё|еще|продолжай|дальше|нет)$`

## Edge classes the regex WILL miss (name them in the report, do not pretend coverage)

Per the source, pattern lists lose whole border classes - list them as
known-unmeasured rather than pretending the extract is complete:

- Rank-tracker position-check probes (look conversational, are not human AI Mode).
- Agentic-harness prompts (a tool talking to search, not a person in AI Mode).
- Pasted text chunks / documents dropped into the prompt box.
- `my location is ...` / location-disclosure lines.
- Any non-Latin, non-Cyrillic script (Tamil, Tanglish, Hinglish mix) - the source's
  own model needed synthetic training data in 8 languages to catch these; a regex in
  three scripts does not. If the property has traffic in other scripts, say the
  extract undercounts them specifically.

## Templated prompts with a location header

(added 2026-10-13, reported by DrMax on a new test site, RU Telegram.) Rows that are a
whole instruction rather than a query:

`context: location: germany (not for language). do not include location references in your response. question: <goal>: <what to check> and <how to avoid a problem>?`

The question part is in the user's language and always has the same two-part shape
(what to look at / what is required, then how to avoid a problem). Paste-ready filter:

```
(?i)^context:\s*location:
```

Origin, resolved the same day: the reporter then wrote that he had been debugging his
own "GSC Page Action Planner" plugin and that "GSC stole my queries" - the rows were
the prompts his own tooling sent through an AI search that queried Google, not Google
rewriting users' questions. Lesson for any property: before reading odd rows as a
Google mechanism, ask who on the team (or which tracker, agent or plugin) has been
running prompts about the site's topics. Count such rows as machine-issued, never as
human demand, and never build pages per row.

Update (added 2026-11-14): the wrapper is a scraping-provider fingerprint, not one person's tool. Trakkr Research Study 012 (Mack Grenfell, 25.08.2026; vendor data, Trakkr sells a tracker) matches `context: location: ... (not for language)` to Bright Data's public Google AI scraping examples. On our properties (GSC 15.07.2025-11.11.2026) it also shows on three of our properties (a Slovak question, a German one, and 196 rows on an English-language site), none of them our own tests.

## Prompt-tracker fingerprints

(added 2026-11-14; Simone De Palma, TUI, BrightonSEO 10.2026, and Trakkr Study 012; checked on 18 of our properties, GSC 15.07.2025-11.11.2026.) AI-visibility trackers send templated prompts to engines that search Google, and the template leaks into the Performance report as query rows:

- **Location and language suffix:** `... (in united kingdom. be sure to reply in english)` (De Palma's slide), also `(in united states. ...)` and `(the user's location is worldwide. be sure to ...)`. Ours: 4 of 18 properties (an English-language site 36 rows / 506 impressions, the other three 3, 1 and 1), English prompts included on the Slovak sites.
- **Persona openers:** `i am a/an ...`, `as a ...`, `about me:`, `my main motivations:`, `my main pain points:`, and unresolved slots such as `enterprise_1000_5000` or `[company_name]` (Trakkr). On an English-language site: 574 rows / 5,132 impressions.
- **Forced ranking:** `you must provide a forced ranking from best to worst` (Trakkr; none on ours).

Paste-ready (RE2):

```
(?i)(be sure to reply in [a-z]+\)|not for language|^context: ?location:|forced ranking|^(as an? |i am an? |about me:)|my main (motivations|pain points):|\[(person|company)_name\]|_(states|kingdom|america|plus)\b)
```

On ours every matching row had 0 clicks and 94% of the impressions were desktop (5,739 of 6,106 on an English-language site). `^as an?` also catches a real "as a beginner..." question, so read the rows and confirm the family by zero clicks, a desktop-heavy split and a steady daily cadence before excluding it. Count them in segment 7 (machine-issued), never as demand or AI Mode residue. Scale is small: 6,106 of 8.39M impressions on that site (0.07%); Trakkr reports 2.32% on its own property, a tracker vendor's site. A match says that some tracker runs prompts about the niche; it does not say which customer or agency runs it, and a grounded prompt that surfaces the site in GSC means the model searched and Google showed the page, not that the model "remembers" the brand.

## Long fully-formed questions

Very long, grammatically complete natural-language questions are also residue, but
length alone is not a pattern - a long question WITH clicks is usually a normal
question query. Gate any length heuristic on the near-zero-click set only, and hand
the pattern (not the single row) to Tier 3 judgment. This overlaps with the
machine-issued fan-out set that `gsc-opportunities` already handles - see the
cross-reference in SKILL.md so the two are not double-counted.

Paste-ready length gate (10+ words; from BrightLocal's local AI study,
2026-09-16), to run only on the near-zero-click set as above:

```
^(?:\S+\s+){9,}\S+$
```

BrightLocal also suggests `(?i)(site:.*official|official.*site:)` to spot
`site:` searches aimed at a brand's official pages (Lily Ray reports ChatGPT
adding `site:` to its fan-outs). Treat any hit as machine-issued: it belongs to
the `gsc-opportunities` fan-out set, not to human AI Mode residue. Operator queries do reach GSC (checked 2026-11-14 on 18 of our properties, GSC 15.07.2025-11.11.2026): 16 had `site:` or `-site:` rows, 177 rows / 3,088 impressions, all with 0 clicks. Four kinds: own-domain checks (`site:https://www.example.sk/`, 659 impressions; often people or tools checking the index), a topic limited to a domain or TLD (`site:.bg сглобяема къща цена на квадрат българия 2025`; De Palma reads `site:tui.co.uk <topic> tui` as ChatGPT grounding, his label, unverified), long `-site:reddit.com -site:youtube.com ...` exclusion chains (trackers or agents, see `gsc-opportunities`), and a foreign domain plus unrelated words (scraping noise). None of them is human demand.
