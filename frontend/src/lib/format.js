const SCRIPT_FONTS = { hi: 'font-deva', gu: 'font-guj', en: 'font-sans' };

export function langFont(lang) {
  return SCRIPT_FONTS[lang] || SCRIPT_FONTS.en;
}

export function langAttr(lang) {
  return lang === 'hi' ? 'hi' : lang === 'gu' ? 'gu' : 'en';
}

export const SLOT_META = {
  morning: { icon: '🌅', en: 'Morning', hi: 'सुबह', gu: 'સવારે' },
  afternoon: { icon: '☀️', en: 'Afternoon', hi: 'दोपहर', gu: 'બપોરે' },
  evening: { icon: '🌆', en: 'Evening', hi: 'शाम', gu: 'સાંજે' },
  night: { icon: '🌙', en: 'Night', hi: 'रात', gu: 'રાત્રે' },
  as_needed: { icon: '🩺', en: 'Only when needed', hi: 'ज़रूरत पड़ने पर', gu: 'જરૂર પડે ત્યારે' },
  weekly: { icon: '📅', en: 'Once a week', hi: 'सप्ताह में एक बार', gu: 'અઠવાડિયામાં એક વાર' },
  alternate_days: { icon: '📅', en: 'Alternate days', hi: 'एक दिन छोड़कर', gu: 'એક દિવસ છોડીને' },
};

export function foodLabel(med, lang) {
  if (med.before_food) {
    return { icon: '🍽️', text: lang === 'hi' ? 'भोजन से पहले' : lang === 'gu' ? 'જમ્યા પહેલાં' : 'Before food' };
  }
  if (med.after_food) {
    return { icon: '🍽️', text: lang === 'hi' ? 'भोजन के बाद' : lang === 'gu' ? 'જમ્યા પછી' : 'After food' };
  }
  return null;
}

export const LANGUAGE_TABS = [
  { code: 'hi', label: 'हिन्दी' },
  { code: 'gu', label: 'ગુજરાતી' },
  { code: 'en', label: 'English' },
];
