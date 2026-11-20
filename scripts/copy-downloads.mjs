import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
const root = new URL('../', import.meta.url);
const artifacts = [
  ['GoldenTime119-android-trial-0.1.3.apk', '9117e9b166941fb2471998e68337adc877e7e1ea9eca01ed3a4ab26bc9b17aae'],
  ['GoldenTime119-android-trial-0.1.2.apk', '8b4e0db0554ce1e89049a32d67d2f44bf2d32e6f31914d836463805ebb4f2c92'],
  ['GoldenTime119-android-trial-0.1.0.apk', 'e760c1a4baaa7ae1d62081b09198fbdb271b4497dbd5de32d8972d47ce349c8d'],
  ['GoldenTime119-android-trial-0.1.1.apk', 'cef405261bc27b93e6c85cb897f8c65109d63fd3995b3a79631059fe0986a5e9'],
];
await mkdir(new URL('dist/client/downloads/', root), { recursive: true });
for (const [filename, expected] of artifacts) {
  const source = new URL('download-assets/' + filename, root);
  if (createHash('sha256').update(await readFile(source)).digest('hex') !== expected) {
    throw new Error('Trial APK differs from the verified release artifact: ' + filename);
  }
  await copyFile(source, new URL('dist/client/downloads/' + filename, root));
}
console.log('Verified Android trial APKs copied to website downloads.');
