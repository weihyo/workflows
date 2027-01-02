const fs = require("node:fs");
const add = require("./add.cjs");

fs.mkdirSync("target", { recursive: true });
fs.writeFileSync("target/cli.cjs", `const add = ${add};\nconsole.log(add(2, 3));\n`);
