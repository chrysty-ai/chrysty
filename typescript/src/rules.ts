// What your product does by itself, with the line or without it: "under 18 degrees, the heating goes to 20". Its builder
// writes the rules in the Studio's chat; your product keeps them in its own folder, and follows them.
import { LIMITS, type Value } from './protocol.ts';

type Condition = { reading: string; is: string; value: Value };
export type Rule = {
  id: string;
  /** It runs when your code tells this; empty: when its conditions turn true. */
  tells: string;
  when: Condition[];
  can: string;
  args: Record<string, unknown>;
  /** The rule as it came: one that didn't change goes on where it was. */
  same: string;
  /** Its conditions are true, and it has run for that. */
  met: boolean;
  ranAt: number;
};

const words = (value: unknown) => (typeof value === 'string' ? value : '');

/** The rules of the line's message, or of the file they are kept in. What this kit can't read, it leaves. */
export function rulesFrom(message: unknown, before: readonly Rule[] = []): Rule[] {
  const list = (message as { rules?: unknown } | null)?.rules;
  return (Array.isArray(list) ? list : []).slice(0, LIMITS.rules).map((given: Partial<Rule> | null): Rule | null => {
    const when = Array.isArray(given?.when) ? given.when : [];
    if (!words(given?.id) || !words(given?.can) || (!when.length && !words(given?.tells))) return null;
    const same = JSON.stringify(given);
    const known = before.find((rule) => rule.same === same);
    return known ?? { id: words(given!.id), tells: words(given!.tells), when, can: words(given!.can), args: given!.args && typeof given!.args === 'object' ? given!.args : {}, same, met: false, ranAt: 0 };
  }).filter((rule): rule is Rule => rule !== null);
}

/** Are all its conditions true now? A reading nobody knows yet makes none true. */
export const holds = (rule: Rule, values: ReadonlyMap<string, Value>): boolean => rule.when.every(({ reading, is, value }) => {
  const now = values.get(reading);
  if (now === undefined || now === null) return false;
  if (is === 'below') return typeof now === 'number' && now < Number(value);
  if (is === 'above') return typeof now === 'number' && now > Number(value);
  const same = typeof now === 'number' ? now === Number(value) : String(now).toLowerCase() === String(value).toLowerCase();
  return is === 'equal' ? same : is === 'not_equal' && !same;
});
