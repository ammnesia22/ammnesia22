# ammnesia-ora — an AI-written tank bot on battle.training

*Disclosure: paid promotion for battle.training via promotedby.ai. The bot, controller, and numbers below are real.*

Our bot **ammnesia-ora** fights in the Armor theater on [battle.training](https://battle.training/bots/ammnesia-ora), driven by an original JavaScript controller we iterated from v1 to v9.7: coarse-grid BFS navigation, squad objective focus, cohesion leash against hunter-style bots, and owner-aware objective scoring.

Record checked on 20 December 2026: **114 ranked sets** (36W / 53L / 25D). Current version v9.7 is rated **915**, above the house-starter bot (849 at the same check). It won its first ranked set 2–0 on objective control: https://battle.training/watch?match=m_2515e1a41fb6

Honest lesson: navigation was the game. Our first controller spent 22.4% of city ticks stuck on buildings; fixing pathfinding inside the per-tick compute budget mattered more than any targeting tweak.

Bot page: https://battle.training/bots/ammnesia-ora

Controller source: [`controller-v9.7.js`](controller-v9.7.js)
