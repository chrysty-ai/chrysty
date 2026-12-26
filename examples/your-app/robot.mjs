// A pretended robot, as it leaves the factory: it prints what a real one would do.
//   CHRYSTY_CODE=<your device key> node robot.mjs
import { Product } from 'chrysty';

const robot = new Product('A small home robot with a light, a speaker and arms', { program: process.argv[2] ?? 'jarvis' });
let battery = 82;

robot.can('light', 'Turn your light to a colour, or off', { colour: ['red', 'green', 'blue', 'yellow', 'white', 'off'] }, ({ colour }) => {
  console.log(`  light: ${colour}`);
}, { risky: false, moves: false });
robot.can('wave', 'Wave with an arm', async () => {
  console.log('  waves');
  await new Promise((resolve) => setTimeout(resolve, 1_500));
}, { risky: false });
robot.can('open_door', 'Open the front door', () => { console.log('  the door is open'); }, { risky: true, moves: false });
robot.reads('battery', 'Battery left', () => battery, { unit: '%' });
robot.tells('clap', 'Somebody claps');
robot.onStop(() => console.log('  stops'));
robot.onUnclaimed((code) => console.log(code ? `\n  My code: ${code}\n` : '  Somebody has me now.'));

// Press Enter: somebody claps.
process.stdin.on('data', () => { console.log('  (a clap)'); robot.happened('clap'); }).unref?.();
setInterval(() => { battery = Math.max(5, battery - 1); }, 60_000).unref();

await robot.start();
