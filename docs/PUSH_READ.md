# How the push rule is checked by eye

Written and committed before any answer exists. December 31, 2026.

**What is checked.** The rule says a push arrives the first moment 3 living attackers stand within 22 m of a site. `make pushcheck` draws 20 real rounds at the second the rule chose, picked with a fixed seed and spread over every site and time group.

**Who looks.** Two AI models from different companies, not a person, and every place that shows the number says so. Each looks at every drawing alone and never sees the other's answers. They are told what the marks in the drawing mean and nothing about which answer would help this project.

**The question.** `right`: at about that second the attackers really did arrive at that site as a group, and it was the first site they hit. `wrong`: wrong site, clearly too early or too late, or not a push at all, for example players only passing by. `unsure`: the drawing does not settle it.

**How it is counted.** A round counts as right only when both say `right`. `unsure` counts as not right. One run, published whichever way it comes out.

**The pass mark.** 16 of 20.
