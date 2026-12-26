// A coffee machine with no hardware: what it brews is printed here, and it talks through the Studio's page.
//
//     npm install https://intelligence.chrysty.dev/kit/chrysty-1.0.0.tgz
//     node --experimental-strip-types coffee.ts
//
// Write in the Studio: "When someone puts a cup under it: ask who is there and how they like their coffee, remember it for
// each person, and make it. The next time you know it already." Then press Enter here: that puts a cup under it.
import { Product } from 'chrysty';

const machine = new Product('A coffee machine in the kitchen');
let water = 80;

machine.can('brew', 'Make one cup. Strength: from 1, light, to 5, strong', { drink: ['espresso', 'cappuccino', 'latte', 'tea', 'hot chocolate'], strength: 'number?' }, async ({ drink, strength }) => {
  if (water < 10) throw new Error('its tank is empty: it needs water');
  console.log(`Brewing: ${drink}, strength ${Math.min(5, Math.max(1, strength ?? 3))}`); // your own code: await pump.brew(…)
  water -= 10;
  return `the ${drink} is ready`;
}, { moves: false });

machine.can('milk', 'Froth some milk', { how: ['hot', 'cold'] }, ({ how }) => {
  console.log(`Milk: ${how}`); // your own code
}, { moves: false });

machine.reads('water', 'Water left in its tank, in %', () => water); // your own code: tank.level()

machine.tells('cup', 'Someone puts a cup under it');
process.stdin.on('data', () => {
  console.log('A cup!');
  machine.happened('cup'); // your own code calls this when it feels one
});

await machine.start();
