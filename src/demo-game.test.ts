import { describe, expect, it } from 'vitest';
import { begin, enter, tell } from './demo-game';
import { daysUntil, number } from './evenings';

const now = new Date('2027-03-10T22:00');
const solutionOf = (saved: ReturnType<typeof begin>, player: number) => saved.evenings.at(-1)!.tips[player];

describe('the game of the demo', () => {
  it('begins with an invitation nobody has answered, days before the first evening', () => {
    const saved = begin('einladung', now);
    expect(tell(saved)).toMatchObject({ accepted: false, points: [0, 0] });
    expect(daysUntil(number(saved.plan.evenings)[0]!, now)).toBe(4);
    expect(begin('nonsense', now)).toEqual(saved);
  });

  it('hides the tips of the host until the guest has sealed too', async () => {
    const saved = begin('tippspiel', now);
    const tonight = () => tell(saved).evenings[3]!;
    expect(daysUntil(number(saved.plan.evenings)[3]!, now)).toBe(0);
    expect(tonight()).toMatchObject({ closed: false, submitted: [true, false], tips: [null, null] });
    await enter(saved, 'evenings/4/tips?player=1', saved.evenings[3]!.tips[0]);
    expect(tonight()).toMatchObject({ closed: true, tips: [saved.evenings[3]!.tips[0], saved.evenings[3]!.tips[0]] });
  });

  it('only chooses answers that the questions have', () => {
    const { plan, evenings } = begin('finale', now);
    evenings.forEach(({ tips, solution }, i) => {
      for (const answers of [...tips, solution]) {
        for (const { id, options } of plan.evenings[i]!.questions) if (answers) expect(options).toContain(answers[id]);
      }
    });
  });

  it('reaches the finale with a tie, so the last solution decides', async () => {
    for (const player of [0, 1]) {
      const saved = begin('finale', now);
      expect(tell(saved)).toMatchObject({ points: [130, 130], book: { wishes: [null, expect.any(String)] } });
      expect(tell(saved).book.evenings[0]!.sentences[0]).toBeNull();
      await enter(saved, 'evenings/7/solution', solutionOf(saved, player));
      const { points, book } = tell(saved);
      expect(points[player]).toBe(210);
      expect(points[1 - player]).toBe(130);
      expect(book.wishes[0]).toEqual(player === 0 ? expect.any(String) : null);
      expect(book.evenings[0]!.sentences[0]).toEqual(expect.any(String));
    }
  });

  it('keeps what the guest writes, and the host answers', async () => {
    const saved = begin('buch', now);
    await enter(saved, 'evenings/4/answer', { text: ' Den mit den Keksen. ' });
    await enter(saved, 'evenings/4/question', { text: 'Tee oder Kakao?' });
    await enter(saved, 'evenings/4/sentence', { text: ' ' });
    await enter(saved, 'wish', { text: 'Frühstück' });
    const { evenings, wishes } = tell(saved).book;
    expect(evenings[3]).toMatchObject({ answers: [expect.any(String), 'Den mit den Keksen.'], questions: [expect.any(String), 'Tee oder Kakao?'], written: [false, false] });
    expect(wishes).toEqual([null, 'Frühstück']);
  });
});
