import { execFileSync } from 'node:child_process';
import { readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const root = 'app/static/js';

function* walk(directory) {
    for (const entry of readdirSync(directory)) {
        const path = join(directory, entry);
        if (statSync(path).isDirectory()) {
            yield* walk(path);
        } else {
            yield path;
        }
    }
}

let failed = false;
for (const file of walk(root)) {
    if (!file.endsWith('.js')) continue;
    try {
        execFileSync(process.execPath, ['--check', file], { stdio: 'inherit' });
    } catch (error) {
        failed = true;
    }
}

if (failed) {
    process.exit(1);
}

console.log('JavaScript syntax OK');
