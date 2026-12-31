# How the push rule is checked by eye

Written and committed before any answer exists. December 31, 2026.

**What is checked.** The rule says a push arrives the first moment 3 living attackers stand within 22 m of a site. `make pushcheck` draws 20 real rounds at the second the rule chose, picked with a fixed seed and spread over every site and time group.

**Who looks.** Two AI models from different companies, not a person, and every place that shows the number says so. Each looks at every drawing alone and never sees the other's answers. They are told what the marks in the drawing mean and nothing about which answer would help this project.

**The question.** `right`: at about that second the attackers really did arrive at that site as a group, and it was the first site they hit. `wrong`: wrong site, clearly too early or too late, or not a push at all, for example players only passing by. `unsure`: the drawing does not settle it.

**How it is counted.** A round counts as right only when both say `right`. `unsure` counts as not right. One run, published whichever way it comes out.

**The pass mark.** 16 of 20.

## Second reading, December 31, 2026

The first reading gave 12 of 20. A tester then found the drawings were faulty: the letter for site A was drawn off the picture, the letter B sat on the bottom edge of the A circle, and a green cross showed where the spike went down later. 12 of 20 stays the result of the plan above, and its answers are in [push_read_first.csv](push_read_first.csv). The plan said one run, so this second reading is extra. It was not planned before the first, and this section was committed together with its answers.

`wst/pushcheck.py` now draws each site's letter in a box inside its own circle and draws nothing from after the arrival. The same 20 rounds (same seed) were drawn again and read again, once. Everything above still applies: two readers, each alone, right only when both say right, pass mark 16.

**Readers.** A: claude-opus-5-6 (Anthropic), through `claude -p` with only the file reading tool. B: gpt-6-sol (OpenAI), through `codex exec` with the 20 images attached. One call each, each in an empty folder that held only the 20 drawings.

**Result.** 15 of 20 right to both. Under the pass mark of 16. So the rule did not pass either time. Every answer is in [push_read.csv](push_read.csv).

**Limits.** These rounds had been read once before with the faulty drawings, so this is a repeat, not a fresh sample. With the later plant gone, a reader can only judge the arrival from the 15 seconds before it. No person looked.

**The exact question both readers got:**

```
You are checking a rule that marks when a group of attackers arrives at a bomb site in a tactical shooter, on a map with three sites A, B and C.

The rule says a push arrives the first moment 3 living attackers stand within 22 m of a site centre. There are 20 drawings in this folder, round-01.png to round-20.png. Each shows one real round at the second the rule chose. Look at every one of the 20 images yourself.

What the marks mean:
- Yellow circle: the site the rule chose, 22 m around its centre. Thin grey circles: the other sites. Each site's letter is in a small box inside its own circle, near the top of that circle.
- Red dots: living attackers at that second. A white ring means inside the yellow circle. A faint red dot is a last known spot from earlier.
- Orange lines: where the attackers were in the 15 seconds before.
- Blue dots: living defenders, last known spot.
- Nothing that happened after that second is drawn.

For each drawing answer one of:
- right: at about that second the attackers really did arrive at that site as a group, and it was the first site they hit.
- wrong: wrong site, clearly too early or too late, or not a push at all, for example players only passing by.
- unsure: the drawing does not settle it.

Do not read or write any other files. Do not run code on the images. Judge by looking.
Reply with only a JSON array of 20 objects, in order, like {"round": 1, "answer": "right", "why": "one short sentence"}.
```
