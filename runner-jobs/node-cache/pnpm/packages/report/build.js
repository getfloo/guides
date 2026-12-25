const billable = require('@fixture/clock');
const minutes = ['20s', '61s', '31s'].map(billable);
require('node:assert/strict').deepEqual(minutes, [1, 2, 1]);
console.log(JSON.stringify({minutes, total: minutes.reduce((a,b) => a+b, 0)}));
