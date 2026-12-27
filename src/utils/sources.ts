// The two-source rule (see CLAUDE.md). Wikipedia, its sister projects and sites that copy it
// can be a question's first source, but never the second.
const WIKIPEDIA_LIKE = [
  'wikipedia', 'wikiwand', 'wikidata', 'wikimedia', 'wikiquote', 'wiki2.', 'wikideck',
  'kiddle', 'grokipedia', 'dbpedia', 'infogalactic', 'alchetron', 'en-academic',
];

// Fan wikis can be extra links, but they never count towards the two sources. "wiki" catches the ones
// with their own address, such as mariowiki.com. Wikipedia and its copies are not fan wikis.
const FAN_WIKIS = ['wiki', 'fandom.com', 'fextralife', 'bulbagarden', 'miraheze', 'tvtropes'];

const siteIn = (link: string | null, names: string[]) => names.some((name) => link?.includes(name));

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
  const sites = sources.map(site);
  if (sites.some((link) => !link)) return 'both sources must be full web links';
  const [first, ...others] = sites.filter((link) => siteIn(link, WIKIPEDIA_LIKE) || !siteIn(link, FAN_WIKIS));
  if (!others.length) return "needs two sources that aren't fan wikis";
  // A question about two facts can have extra links, but one must still be a different site.
  const second = others.filter((other) => !siteIn(other, WIKIPEDIA_LIKE));
  if (!second.length) return 'the second source is Wikipedia or a copy of it';
  if (second.every((other) => other === first)) return 'both sources are the same site';
  return null;
};
