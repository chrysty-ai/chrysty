import { Product } from 'chrysty';

const robot = new Product('A home robot with wheels');
robot.hears(); // with its microphone
robot.speaks(); // with its loudspeaker

robot.can('drive', 'Drive to a room: kitchen, living room or bedroom', { room: 'text' }, async ({ room }) => {
  console.log('Driving to the', room); // your own code: await wheels.goTo(room)
});

robot.reads('battery', 'Battery left, in %', () => 82); // your own code: power.level()

await robot.start();
