/**
 * The player's choices from the menu (looks, name, settings), kept in this browser (localStorage).
 * Small and plain on purpose: when multiplayer comes, `look` and `name` are what other players get.
 */
export type Gender = 'm' | 'f';

export interface Look {
  gender: Gender;
  hair: string;        // a key of HAIRS[gender]
  hairColor: string;   // a key of HAIR_COLORS
}

export interface Profile {
  look: Look;
  name: string;
  sens: number;        // mouse / drag sensitivity multiplier
  showFps: boolean;
  quality: 'auto' | 'high' | 'mid' | 'low';   // 画质 (src/tier.ts); takes effect on the next start
  // 自动 ran slow on this graphics chip: it starts at this tier from now on (src/tier.ts, TierWatch)
  autoCap: { gpu: string; tier: 'mid' | 'low' } | null;
}

export const HAIRS: Record<Gender, [string, string][]> = {
  m: [['short', '短碎发'], ['buzz', '寸头'], ['side', '偏分']],
  f: [['pony', '马尾'], ['bob', '齐耳短发'], ['long', '披肩长发']],
};

export const HAIR_COLORS: Record<string, [string, string]> = {
  black: ['#17130f', '黑色'],
  darkbrown: ['#33251b', '深棕'],
  brown: ['#553a27', '棕色'],
};

export const DEFAULT_PROFILE: Profile = {
  look: { gender: 'm', hair: 'short', hairColor: 'black' },
  name: '',
  sens: 1,
  showFps: true,
  quality: 'auto',
  autoCap: null,
};

const KEY = 'fz-profile-v1';

function clean(p: any): Profile {
  const d = DEFAULT_PROFILE;
  const gender: Gender = p?.look?.gender === 'f' ? 'f' : 'm';
  const hairs = HAIRS[gender].map((h) => h[0]);
  return {
    look: {
      gender,
      hair: hairs.includes(p?.look?.hair) ? p.look.hair : hairs[0],
      hairColor: p?.look?.hairColor in HAIR_COLORS ? p.look.hairColor : d.look.hairColor,
    },
    name: typeof p?.name === 'string' ? p.name.slice(0, 12) : d.name,
    sens: typeof p?.sens === 'number' && p.sens >= 0.2 && p.sens <= 3 ? p.sens : d.sens,
    showFps: typeof p?.showFps === 'boolean' ? p.showFps : d.showFps,
    quality: ['auto', 'high', 'mid', 'low'].includes(p?.quality) ? p.quality : d.quality,
    autoCap: typeof p?.autoCap?.gpu === 'string' && (p.autoCap.tier === 'mid' || p.autoCap.tier === 'low')
      ? { gpu: p.autoCap.gpu, tier: p.autoCap.tier } : null,
  };
}

export function loadProfile(): Profile {
  try {
    const s = localStorage.getItem(KEY);
    return clean(s ? JSON.parse(s) : null);
  } catch {
    return clean(null);
  }
}

export function saveProfile(p: Profile) {
  try {
    localStorage.setItem(KEY, JSON.stringify(p));
  } catch {
    /* private mode or storage full: the choice still holds for this visit */
  }
}
