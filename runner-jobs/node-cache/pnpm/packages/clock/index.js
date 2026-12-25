const ms = require('ms');
module.exports = (duration) => Math.ceil(ms(duration) / 60000);
