import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';

const kinds = ['classic', 'extension', 'crossover', 'experiment'];

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function hasText(value) {
  return typeof value === 'string' && value.trim() !== '';
}

async function build(manifest) {
  check(manifest, '사용법: node build-gallery.mjs round.json');
  const dir = dirname(manifest);
  const round = JSON.parse(await readFile(manifest, 'utf8'));
  const { title, reason, scope, level, width, height, items } = round;
  check(hasText(title) && hasText(reason), 'title과 reason이 필요합니다.');
  check(['ux', 'structure', 'visual'].includes(scope), 'scope 값을 확인하세요.');
  check(['normal', 'high'].includes(level), 'level 값을 확인하세요.');
  check([width, height].every(n => Number.isSafeInteger(n) && n > 0), 'width와 height는 양의 정수여야 합니다.');
  check(Array.isArray(items) && items.length, '시안이 하나 이상 필요합니다.');

  const seen = new Set();
  const sources = new Map();
  for (const item of items) {
    const { id, kind, parts } = item;
    check(hasText(id) && /^[A-Z0-9][A-Z0-9_-]*$/.test(id) && id !== 'GALLERY', '잘못된 시안 ID');
    check(!seen.has(id), id + ' ID가 중복됩니다.');
    seen.add(id);
    check(kinds.includes(kind), id + ' kind 값을 확인하세요.');
    for (const key of ['name', 'intent', 'approach', 'inspiration', 'benefit', 'tradeoff']) {
      check(hasText(item[key]), id + '에 ' + key + ' 값이 필요합니다.');
    }
    check(Array.isArray(parts) && parts.length && parts.every(hasText), id + ' 선택할 요소가 필요합니다.');
    item.parts = parts.map(part => part.trim());
    check(new Set(item.parts).size === parts.length, id + ' 요소 이름이 중복됩니다.');

    item.html = (await readFile(join(dir, id + '.html'), 'utf8')).trim();
    check(item.html, id + ' 화면이 비어 있습니다.');
    check(!sources.has(item.html), '화면 중복 ' + sources.get(item.html) + ' / ' + id);
    sources.set(item.html, id);
  }

  const template = await readFile(new URL('../assets/gallery.html', import.meta.url), 'utf8');
  const data = JSON.stringify(round).replaceAll('<', '\\u003c');
  const digest = createHash('sha256').update(data).digest('hex').slice(0, 16);
  const page = template.replace('<!--ROUND-->', () => data).replace('<!--KEY-->', digest);
  const output = join(dir, 'gallery.html');
  await writeFile(output, page);
  console.log(output + ' · ' + items.length + '개 시안');
}

build(process.argv[2]).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
