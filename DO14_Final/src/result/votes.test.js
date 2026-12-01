const { collectVotesFromResult } = require('./votes');

test('aggregates counts for both options', () => {
  const result = { rows: [{ vote: 'a', count: '3' }, { vote: 'b', count: '5' }] };
  expect(collectVotesFromResult(result)).toEqual({ a: 3, b: 5 });
});

test('defaults an option with no votes to 0', () => {
  const result = { rows: [{ vote: 'a', count: '7' }] };
  expect(collectVotesFromResult(result)).toEqual({ a: 7, b: 0 });
});

test('returns zeros for both options when there are no votes yet', () => {
  expect(collectVotesFromResult({ rows: [] })).toEqual({ a: 0, b: 0 });
});

test('parses the count column from a string to a number', () => {
  const result = { rows: [{ vote: 'a', count: '42' }] };
  const votes = collectVotesFromResult(result);
  expect(votes.a).toBe(42);
  expect(typeof votes.a).toBe('number');
});
