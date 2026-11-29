const {test} = require('node:test');
const assert = require('node:assert/strict');
const opening = require('../static/js/call-opening.js');

test('a brief greeting allows the character to continue without another courtesy question', () => {
  for (const text of ['A lô', 'Alo?', 'Vâng, tôi nghe.', 'Dạ', 'Nghe đây']) assert.equal(opening.isGreeting(text), true);
  assert.equal(opening.afterHello('Alo, mình là Minh. Bạn nhớ cuộc hẹn chứ?'), 'mình là Minh. Bạn nhớ cuộc hẹn chứ?');
  assert.equal(opening.afterHello('Chào bạn, mình là Minh.'), 'Chào bạn, mình là Minh.');
});

test('questions, refusal and substantive replies are never swallowed as a greeting', () => {
  for (const text of ['Alo, ai đấy?', 'Không, tôi bận', 'Tạm biệt', 'Tôi không muốn nói chuyện', 'Vâng, nhưng giao dịch gì?']) {
    assert.equal(opening.isGreeting(text), false, text);
  }
});
