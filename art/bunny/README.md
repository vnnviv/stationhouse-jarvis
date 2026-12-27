# The bunny

The drawings for the bunny that will help on the screen. Jarvis does not use them yet.

| Emote | When it is for |
| --- | --- |
| `wave` | Saying hello |
| `listen` | You are talking |
| `point` | Something is highlighted |
| `think` | Working on your question |
| `read` | It is your turn to read |
| `talk` | Explaining out loud |
| `hug` | A paper is hard |
| `cheer` | Your guess held up in a test |
| `hide` | Jarvis got something wrong |
| `melt` | A long run failed |
| `sleep` | Jarvis is paused |
| `aboard` | You claimed a task |

`emotes/` holds one animated picture for each, and a `-still` picture for people who turn motion off.

## Changing a drawing

`rig.js` draws the bunny, and `emotes.js` says how each emote moves. To draw one again, for example `wave`:

```
npm install --no-save playwright
npx playwright install chromium
pip install pillow
node render.js wave
python webp.py wave
```
