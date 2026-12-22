// Clay is vendored, as in the other faces: the npm package's manifest predates
// the new platforms and fails the build's platform check.
var Clay = require('./clay');
var clay = new Clay(require('./config'));
