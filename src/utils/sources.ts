// The two-source rule (see CLAUDE.md). Wikipedia, its sister projects and sites that copy it
// can be a question's first source, but never the second.
const WIKIPEDIA_LIKE = [
  'wikipedia', 'wikiwand', 'wikidata', 'wikimedia', 'wikiquote', 'wiki2.', 'wikideck',
  'kiddle', 'grokipedia', 'dbpedia', 'infogalactic', 'alchetron', 'en-academic',
];

const site = (link: string): string | null => {
  try {
    const url = new URL(link);
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.hostname.replace(/^www\./, '') : null;
  } catch {
    return null;
  }
};

// What is wrong with a question's sources, or null if they follow the rule.
export const sourceProblem = (sources?: string[]): string | null => {
  if (!sources || sources.length < 2) return 'needs two sources';
  const [first, ...others] = sources.map(site);
  if (!first || others.some((other) => !other)) return 'both sources must be full web links';
  // A question about two facts can have extra links, but one must still be a different site.
  const second = others.filter((other) => !WIKIPEDIA_LIKE.some((name) => other?.includes(name)));
  if (!second.length) return 'the second source is Wikipedia or a copy of it';
  if (second.every((other) => other === first)) return 'both sources are the same site';
  return null;
};
