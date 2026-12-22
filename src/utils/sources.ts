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
  if (sources?.length !== 2) return 'needs two sources';
  const [first, second] = sources.map(site);
  if (!first || !second) return 'both sources must be full web links';
  if (WIKIPEDIA_LIKE.some((name) => second.includes(name))) return 'the second source is Wikipedia or a copy of it';
  if (first === second) return 'both sources are the same site';
  return null;
};
