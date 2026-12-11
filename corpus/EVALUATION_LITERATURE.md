# Evaluation: references and a protocol sketch

Collected for the article on the two sifting channels (anomaly and continuity). Every reference below was
checked with a web search in December 2026 (title, authors, venue). Where only the abstract or a summary was
seen, that is noted; read the paper before citing a specific detail.

The pipeline produces three things to evaluate:

1. **the pool** (what the sifting channels pick)
2. **the narrative** (written from the pool)
3. **the dialogue** (written from the narrative and the pool, then spoken in the game)

The showcase is the dialogue, so it gets its own measures and is not evaluated only through the narrative.

---

## 1. Story sifting: how the field evaluates

- **Ryan, Mateas, Wardrip-Fruin (2015).** *Open Design Challenges for Interactive Emergent Narrative.* ICIDS 2015,
  LNCS 9445. [DOI 10.1007/978-3-319-27036-4_2](https://doi.org/10.1007/978-3-319-27036-4_2),
  [PDF](https://users.soe.ucsc.edu/~jor/publications/ryanOpenDesignChallengesForInteractiveEmergentNarrative.pdf).
  - It names **story recognition** and **story support** as open challenges: emergent stories go unnoticed unless
    the system finds and showcases them.
  - This is the framing for both channels, and for the dialogue as story support.
- **Ryan (2018).** *Curating Simulated Storyworlds.* PhD thesis, UC Santa Cruz.
  [eScholarship](https://escholarship.org/uc/item/1340j5h2).
  - The origin of "story sifting" and curationist emergent narrative.
- **Kreminski, Dickinson, Wardrip-Fruin (2019).** *Felt: A Simple Story Sifter.* ICIDS 2019, LNCS 11869, 267–281.
  [DOI 10.1007/978-3-030-33894-7_27](https://doi.org/10.1007/978-3-030-33894-7_27).
- **Kreminski, Dickinson, Mateas (2021).** *Winnow: A Domain-Specific Language for Incremental Story Sifting.*
  AIIDE 2021, 156–163. [DOI 10.1609/aiide.v17i1.18903](https://doi.org/10.1609/aiide.v17i1.18903).
- **Kreminski, Dickinson, Wardrip-Fruin, Mateas (2022).** *Select the Unexpected: A Statistical Heuristic for Story
  Sifting.* ICIDS 2022, LNCS 13762, 292–308. [PDF](https://mkremins.github.io/publications/StU_ICIDS2022.pdf).
  - The closest prior work to the anomaly channel: it ranks sifting matches by how statistically unexpected
    they are.
  - Its evaluation method was not checked; read it.
- **Leong, Porteous, Thangarajah (2022).** *Automated Sifting of Stories from Simulated Storyworlds* (ARC SIFT).
  IJCAI 2022, 4950–4956. [DOI 10.24963/ijcai.2022/686](https://doi.org/10.24963/ijcai.2022/686).
  - It sifts by matching relationship arcs to a query arc, and reports a user study.
  - Only the abstract and talk summary were seen.
- **Clothier, Millard (2023).** *Awash: Prospective Story Sifting Intervention for Emergent Narrative.* ICIDS 2023.
  [DOI 10.1007/978-3-031-47655-6_12](https://doi.org/10.1007/978-3-031-47655-6_12),
  [PDF](https://eprints.soton.ac.uk/482864/1/Awash.pdf).
  - A qualitative two-condition study: did the intervention improve narrative completeness without hurting
    emergent narrative aesthetics?
  - The closest model for a **with vs. without** comparison.
- **Kreminski, Wardrip-Fruin, Mateas.** *Authoring for Story Sifters.*
  [PDF](https://mkremins.github.io/publications/AuthoringSifters_TAP.pdf).
  - States that none of the sifting tools had been through a formal user study at the time of writing.

**Takeaway.**
- Sifting is mostly evaluated by demonstration or technical measures (e.g. the number of partial matches).
  User studies are few and small.
- No standard protocol exists to copy. The gap is worth stating, and a judged-continuity protocol with an
  agreement measure is a contribution in itself.

## 2. Narrative evaluation

- **Chhun, Colombo, Suchanek, Clavel (2022).** *Of Human Criteria and Automatic Metrics: A Benchmark of the
  Evaluation of Story Generation.* COLING 2022, 5794–5836. [ACL Anthology](https://aclanthology.org/2022.coling-1.509).
  - Six human criteria, each on a 5-point Likert scale, three raters per story (the HANNA dataset):
    - Relevance
    - Coherence
    - Empathy
    - Surprise
    - Engagement
    - Complexity
  - Finds automatic metrics weak, and recommends human evaluation.
- **Purdy, Wang, He, Riedl (2018).** *Predicting Generated Story Quality with Quantitative Measures.* AIIDE 2018,
  95–101. [DOI 10.1609/aiide.v14i1.13021](https://doi.org/10.1609/aiide.v14i1.13021).
  - Cheap proxies (grammaticality, temporal ordering, local contextuality, narrative productivity) validated
    against human ratings.
- **Yang, Jin (2024).** *What Makes a Good Story and How Can We Measure It? A Comprehensive Survey of Story
  Evaluation.* [arXiv 2408.14622](https://arxiv.org/abs/2408.14622).
  - A survey of criteria, datasets and metrics; useful for the related-work section.
- **Fabbri et al. (2021).** *SummEval: Re-evaluating Summarization Evaluation.* TACL 9, 391–409.
  [ACL Anthology](https://aclanthology.org/2021.tacl-1.24).
  - Human criteria: coherence, **consistency**, fluency, relevance.
  - Our narrative is a summary of logs, so **consistency (faithfulness to the source)** applies directly. The
    "bonded panther" error is exactly this kind of failure.

## 3. Dialogue evaluation

- ***A Framework for Exploring Player Perceptions of LLM-Generated Dialogue in Commercial Video Games.*** Findings
  of EMNLP 2023. [PDF](https://aclanthology.org/2023.findings-emnlp.151.pdf).
  - 28 players compared GPT-4 lines with the designers' lines in Disco Elysium, using pairwise preferences plus
    free-text comments.
  - Players preferred the designers' lines, and the authors point to **grounding in game state** as the gap.
  - This supports judging our lines on grounding, and the pairwise format suits our condition comparisons.
- **Smith et al. (2022).** *Human Evaluation of Conversations is an Open Problem: comparing the sensitivity of
  various methods for evaluating dialogue agents.* 4th Workshop on NLP for Conversational AI, 77–97.
  [ACL Anthology](https://aclanthology.org/2022.nlp4convai-1.8).
  - Compares per-turn vs. per-dialogue and pairwise vs. single-model ratings. No single method wins.
  - **Pairwise per-dialogue** works best when differences only show over several turns, as with a session's
    worth of lines.
- **Recent NPC-dialogue preprints** (seen only as search snippets; check before citing). One mapping study
  ([arXiv 2611.05427](https://arxiv.org/html/2611.05427v1)) reports that:
  - LLM-NPC work has no shared believability benchmark and uses incompatible scales;
  - grounding in the world state is near-universal.

## 4. Player experience

- **Vermeulen, Roth, Vorderer, Klimmt (2010).** *Measuring User Responses to Interactive Stories: Towards a
  Standardized Assessment Tool.* ICIDS 2010, LNCS 6432, 38–43.
  [DOI 10.1007/978-3-642-16638-9_7](https://doi.org/10.1007/978-3-642-16638-9_7).
  - Self-report scales for interactive storytelling, validated with 80 players.
- **Busselle, Bilandzic (2009).** *Measuring Narrative Engagement.* Media Psychology 12(4), 321–347.
  [DOI 10.1080/15213260903287259](https://doi.org/10.1080/15213260903287259).
  - Four dimensions: attentional focus, emotional engagement, narrative presence, narrative understanding.
  - Built for film and TV, so items need light adaptation for a game.

## 5. Agreement between raters

- **Hayes, Krippendorff (2007).** *Answering the Call for a Standard Reliability Measure for Coding Data.*
  Communication Methods and Measures 1(1), 77–89.
  [DOI 10.1080/19312450709336664](https://doi.org/10.1080/19312450709336664).
  - Krippendorff's α works for any number of raters, missing ratings, and nominal or ordinal scales.
  - Use it for the topic labels (nominal), the continuity strength (ordinal) and the thread links.

---

## Protocol sketch (one level per output)

Raters never see which condition produced what. Conditions:
- anomaly channel only;
- original;
- provenance;
- provenance filtered;
- the random reference-channel control.

### Level 1: the pool

| Measure | How | Notes |
|---|---|---|
| Continuity strength | Per event, none / weak / medium / high (as in `gold/judged_events.csv`) | Anomaly events mixed in as decoys |
| Topic | Fixed list (CONTINUITY.md kinds + other) | α, nominal |
| Thread links | "Which earlier event or line does this continue?", picked from a list | α on links |
| Thread count | Threads spanning at least 2 sessions | From the link graph |
| Longest thread | Longest chain of links | Report next to redundancy and interest: repetition inflates it |
| Thread recall | Share of gold threads a condition keeps alive | Relative to the judged set |

### Level 2: the narrative

- **HANNA criteria, a subset:** relevance, coherence, surprise, engagement.
- **Faithfulness:** SummEval-style consistency. Also count claims the logs don't support (e.g. "bonded
  panther").
- **Thread uptake:** for each judged thread in the pool, does the narrative mention it? Does it link to what was
  said before, or retell it as new?

### Level 3: the dialogue (the showcase)

Per line, rated by humans:
- **Grounded:** does what the line says match its source logs? The cited sources make this checkable.
- **Continuity:** does it refer back to an earlier line or thread?
- **In character:** is it consistent with the colonist's bio?
- **Natural:** does it read like something said in passing?

Per session, pairwise between conditions (Smith et al. 2022; the Disco Elysium study):
- "Which set of lines makes the colony feel more like an ongoing story?"
- "Which would you rather hear in game?"

Automatic, from the logs (no raters needed):
- valid cited sources;
- lines per colonist;
- copy/echo rate against earlier lines (the harness check);
- topic spread (the hauling echo).

### Level 4: players (the student project)

- Play with the system on vs. off, or provenance vs. original.
- Then fill in the narrative engagement scale (adapted) and Vermeulen et al.'s items, plus a short interview on
  whether the spoken lines connected to what they remembered.

### Statistics

- Krippendorff's α for every rated item.
- Paired tests across sessions (e.g. Wilcoxon signed-rank), given the small number of sessions.
- Report effect sizes, not only p-values.
