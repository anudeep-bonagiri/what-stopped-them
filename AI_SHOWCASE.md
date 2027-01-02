# One stricter rule, made in PyCharm, changed three of four answers

The story of one night's update to What Stopped Them, January 2, 2027. Every line here comes from [docs/JETBRAINS_LOG.md](docs/JETBRAINS_LOG.md), which was written while it happened, or from the repo's history.

## Why there was an update at all

The page says what stopped an opponent's favourite attack. All of it rests on one rule: the second a push "arrives" at a site. On December 31 two AI models from different companies looked at 20 drawn rounds and had to agree the rule was right. They agreed on 12. The pass mark was 16. What they kept writing was "still at the edge of the circle".

## Who did what

- **I** signed in to PyCharm, opened the project, switched on its MCP server and decided what goes public.
- **Claude** read the code, studied which stricter rule to try, and made the edits through PyCharm's own MCP server.
- **PyCharm 2026.3.2** took every code edit, inspected every changed file, and ran the first test.
- **Two other model runs**, one from Anthropic and one from OpenAI, judged the result. Neither saw the code or the other's answers.

JetBrains Air and Junie were not used.

| PyCharm tool | What it did here |
|---|---|
| `apply_patch` | Put the new arrival rule into `wst/pushes.py`, then the tests and every place that states the rule |
| Test runner | Ran `test_edge_of_radius`, which failed as it should: it still described the old rule |
| `lint_files` | Checked each changed file. Found the same function in a file three times |
| `create_new_file` | Put in files that had been written and tried in a scratch copy first |
| `read_file`, `git_status` | Kept working while a prompt held up every edit |

## What happened

1. **The rule.** Three attackers within 22 m was not enough. Now one of them also has to stand within 13 m, where 99% of the plants on Haven go down. It was chosen only on match series with an odd number, so the even ones stayed unread for the test.
2. **The answers moved.** After the rebuild, four answers still held up, but three of the four were different ones. Only Omen blind on late C was in both lists.
3. **PyCharm said stop.** Claude asked it to run a command. PyCharm put up a window for me to allow it, and no edit could go in while that window was open. Claude did not work around it. I closed the window myself.
4. **Then everything arrived at once.** The patches sent while the window was open had been waiting in a line. When it closed, they all went in, so one function was in the file three times. PyCharm's inspection said so: "Redeclared 'by_fold' defined above without usage" and "Dictionary contains duplicate keys". Both files were put right before anything was built.
5. **Our own script was wrong too.** It printed "It held up again" about a result that had only 5 rounds behind it. It now needs 20 on each side, and the check that guards it is stricter too.
6. **A picture caught what the checks did not.** The page now opens on an attack with seven abilities, and after a hold the keys ran into each other. Every check had passed. One screenshot showed it.

## Did the new rule pass?

No. The plan, the seed and the pass mark were committed before a single drawing was made. On 20 new rounds both models said right on **14**. The mark was 16. It is on the page, in the README and in [docs/PUSH_READ.md](docs/PUSH_READ.md) with every answer.

It did tell us what to fix next. In two of the six misses the rule had counted an attacker who died at that very second.

## What we would tell another team

- **Let the IDE inspect what the agent just did, every time.** The doubled function came from a queue, not from a bad edit, and nobody would have gone looking for it.
- **A prompt that waits for a person blocks more than its own command.** Ask the agent to stop and say so. Do not let it send the same edit again.
- **Change one rule, then look at what moved.** Three of four answers changed. Without the old list next to the new one we would never have known how much hung on that line.
