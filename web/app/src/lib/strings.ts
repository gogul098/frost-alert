// Every Hindi string on screen lives in this file, next to its English twin.
//
// PROOFREAD: NOT YET. These Hindi strings were written for the hackathon and need a native speaker's read before a
// farmer sees them. Mark each fixed line in PROOFREAD_LOG below. The spoken message and the action sentence are NOT here:
// they come from the alert's own `text.hi` (the advisory service's hand-written templates), never from this file.
//
// Rules: simple spoken Hindi (Punjab, Haryana); numbers stay as digits; no English words inside a Hindi string except
// "WhatsApp" and "°C".
import type { Band, FrostSeen } from '../types'

export type Lang = 'hi' | 'en'

export const PROOFREAD = { hi: false, by: null as string | null, date: null as string | null }
export const PROOFREAD_LOG: string[] = []

type Pair = { en: string; hi: string }

export const S = {
  langHi: { en: 'हिन्दी', hi: 'हिन्दी' },
  langEn: { en: 'English', hi: 'English' },
  langSwitch: { en: 'Language', hi: 'भाषा' },

  tonight: { en: 'Tonight', hi: 'आज रात' },
  thatEvening: { en: 'That evening', hi: 'उस शाम' },
  frostRisk: { en: 'frost risk', hi: 'पाले का खतरा' },
  tonightLower: { en: 'tonight', hi: 'आज रात' },
  thatNight: { en: 'that night', hi: 'उस रात' },
  lowLying: { en: 'low-lying field', hi: 'निचला खेत' },
  whatToDo: { en: 'What to do', hi: 'क्या करें' },
  nextNights: { en: 'Next nights', hi: 'अगली रातें' },
  wordsTemplate: { en: 'Words from a hand-checked template', hi: 'शब्द जाँचे हुए साँचे से' },
  wordsBedrock: { en: 'Worded by Amazon Bedrock', hi: 'शब्द Amazon Bedrock से' },
  numbersChecked: { en: 'Numbers checked by code', hi: 'अंक कोड ने जाँचे' },

  voiceTitle: { en: 'Voice note · Hindi', hi: 'आवाज़ संदेश · हिन्दी' },
  voiceSeconds: { en: '{n} seconds', hi: '{n} सेकंड' },
  voiceSubtitles: { en: 'English subtitles below', hi: 'नीचे लिखा भी है' },
  voiceMissing: { en: 'The voice note is not available for this evening.', hi: 'इस शाम का आवाज़ संदेश नहीं है।' },
  voicePlay: { en: 'Play the voice note in Hindi', hi: 'आवाज़ संदेश सुनें' },
  voicePause: { en: 'Pause the voice note', hi: 'आवाज़ संदेश रोकें' },
  showHindi: { en: 'Show the Hindi text', hi: 'हिन्दी में पढ़ें' },
  hideHindi: { en: 'Hide the Hindi text', hi: 'हिन्दी छिपाएँ' },
  inEnglish: { en: 'In English', hi: 'In English' },

  share: { en: 'Share to WhatsApp', hi: 'WhatsApp पर भेजें' },
  opening: { en: 'Opening…', hi: 'खुल रहा है…' },

  nextMorning: { en: 'Next morning', hi: 'अगली सुबह' },
  question: { en: 'Did frost hit your field?', hi: 'क्या आपके खेत में पाला पड़ा?' },
  oneTap: { en: 'One tap. Your answer goes on the public score.', hi: 'बस एक बार दबाएँ। आपका जवाब सबके सामने स्कोर में जुड़ेगा।' },
  yes: { en: 'Yes', hi: 'हाँ' },
  no: { en: 'No', hi: 'नहीं' },
  unsure: { en: 'Not sure', hi: 'पता नहीं' },
  sending: { en: 'Sending…', hi: 'भेज रहे हैं…' },
  youSaid: { en: 'You said {answer}. Thank you.', hi: 'आपने कहा: {answer}। धन्यवाद।' },
  onScore: { en: 'Your answer is on the public score', hi: 'आपका जवाब स्कोर में जुड़ गया' },
  change: { en: 'Change answer', hi: 'जवाब बदलें' },
  sendFailed: { en: 'Your answer did not reach us.', hi: 'आपका जवाब हम तक नहीं पहुँचा।' },
  tooMany: { en: 'Too many answers at once. Wait a moment and try again.', hi: 'अभी बहुत जवाब आ रहे हैं। थोड़ी देर बाद फिर दबाएँ।' },
  tryAgain: { en: 'Try again', hi: 'फिर कोशिश करें' },
  replay: { en: 'Replay', hi: 'पुरानी शाम' },

  stationNotIn: { en: 'The station reading for this morning is not in yet. We said {pct}%.', hi: 'आज सुबह का स्टेशन का तापमान अभी नहीं आया। हमने {pct}% कहा था।' },
  stationSaid: { en: 'Station: {temp}. We said {pct}%.', hi: 'स्टेशन: {temp}। हमने {pct}% कहा था।' },
  stationDetail: { en: '{station} station, lowest air temperature at 2 m', hi: '{station} मौसम स्टेशन, ज़मीन से 2 मीटर ऊपर हवा का सबसे कम तापमान' },
  coldNight: { en: 'a cold night ({line} °C or below)', hi: 'ठंडी रात ({line} °C या उससे कम)' },

  pendingEyebrow: { en: 'Working on it', hi: 'काम चल रहा है' },
  pendingTitle: { en: 'Tonight’s call is being made', hi: 'आज रात की सलाह बन रही है' },
  pendingBody: { en: 'The nightly run is scoring each area now. This card fills in by itself.', hi: 'हर इलाके का हिसाब अभी हो रहा है। यह कार्ड अपने आप भर जाएगा।' },
  noRunEyebrow: { en: 'Not yet', hi: 'अभी नहीं' },
  noRunTitle: { en: 'Tonight’s call is not out yet', hi: 'आज रात की सलाह अभी नहीं आई' },
  noRunBody: {
    en: 'It is made every evening at 4:30 PM India time, before dusk. Come back after that, or hear a real past evening below.',
    hi: 'यह हर शाम 4:30 बजे, अंधेरा होने से पहले बनती है। उसके बाद देखें, या नीचे एक पुरानी असली शाम सुनें।',
  },
  failedEyebrow: { en: 'No call tonight', hi: 'आज रात कोई सलाह नहीं' },
  failedTitle: { en: 'The 4:30 PM run failed.', hi: 'शाम 4:30 बजे का काम पूरा नहीं हुआ।' },
  failedSafe: { en: 'Do not read this as safe.', hi: 'इसे सुरक्षित न समझें।' },
  failedBody: {
    en: 'Check the sky yourself tonight: clear, still and dry evenings are the cold ones.',
    hi: 'आज रात खुद आसमान देखें: साफ़, शांत और सूखी शामें सबसे ठंडी होती हैं।',
  },

  areaAnswers: { en: 'In your area this morning: {yes} said yes, {no} said no.', hi: 'आपके इलाके में आज सुबह: {yes} ने हाँ कहा, {no} ने नहीं।' },
  areaDemo: { en: 'This count includes demo answers.', hi: 'इस गिनती में नमूना जवाब भी हैं।' },

  offline: { en: 'No signal. This is the last card saved on this phone.', hi: 'नेटवर्क नहीं है। यह इस फ़ोन में रखा पिछला कार्ड है।' },
  pushAsk: { en: 'Get the dusk alert on this phone', hi: 'शाम की सूचना इस फ़ोन पर पाएँ' },
  pushWhy: {
    en: 'One alert at dusk when the call is amber or red. No alert does not mean no frost: open the card to check.',
    hi: 'जब खतरा कुछ या ज़्यादा हो, शाम को एक सूचना। सूचना न आए तो भी पाला पड़ सकता है: कार्ड खोलकर देखें।',
  },
  pushOn: { en: 'Dusk alerts are on for this phone', hi: 'इस फ़ोन पर शाम की सूचना चालू है' },
  pushTurnOff: { en: 'Turn off', hi: 'बंद करें' },
  pushDenied: { en: 'Alerts are blocked for this site in the browser’s settings.', hi: 'ब्राउज़र की सेटिंग में इस साइट की सूचनाएँ बंद हैं।' },
  pushFailed: { en: 'Alerts could not be changed. Try again.', hi: 'सूचना बदल नहीं सकी। फिर कोशिश करें।' },
} satisfies Record<string, Pair>

export type Key = keyof typeof S

/** One string in the chosen language, with {name} filled in. */
export function t(key: Key, lang: Lang, vars?: Record<string, string | number>): string {
  let s = S[key][lang]
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v))
  return s
}

// One word per band everywhere (card, tiles): कम / कुछ / ज़्यादा, always with खतरा, as the advisory's own
// "पाले का खतरा कम है" uses कम for the low band.
export const BAND_WORD: Record<Band, Pair> = {
  green: { en: 'Low frost risk', hi: 'पाले का कम खतरा' },
  amber: { en: 'Some frost risk', hi: 'पाले का कुछ खतरा' },
  red: { en: 'High frost risk', hi: 'पाले का ज़्यादा खतरा' },
}

export const BAND_SHORT: Record<Band, Pair> = {
  green: { en: 'Low', hi: 'कम खतरा' },
  amber: { en: 'Some', hi: 'कुछ खतरा' },
  red: { en: 'High', hi: 'ज़्यादा खतरा' },
}

export const CROP: Record<string, Pair> = {
  potato: { en: 'Potato', hi: 'आलू' },
  mustard: { en: 'Mustard', hi: 'सरसों' },
}

export const ANSWER: Record<FrostSeen, Key> = { yes: 'yes', no: 'no', unsure: 'unsure' }

const MONTHS_HI = ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर']
const DAYS_HI = ['रवि', 'सोम', 'मंगल', 'बुध', 'गुरु', 'शुक्र', 'शनि']

/** "शनि, 10 जनवरी" (with the year when asked; without the weekday for small tiles). */
export function fmtDateHi(iso: string, opts: { year?: boolean; weekday?: boolean } = {}): string {
  const [y, m, d] = iso.split('-').map(Number)
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay()
  const day = `${d} ${MONTHS_HI[m - 1]}${opts.year ? ` ${y}` : ''}`
  return opts.weekday === false ? day : `${DAYS_HI[wd]}, ${day}`
}

/** Hindi sentences of a message, each with its "।". */
export function sentencesHi(text: string): string[] {
  return (text.match(/[^।]+।?/g) ?? []).map((x) => x.trim()).filter(Boolean)
}

/**
 * The action sentence and the "do it by" sentence, cut from the alert's own `text.hi`. The message is built as
 * [chance sentence] [action sentences] [do-by sentence when there is a time], so nothing here is translated by us.
 * Returns null when the text does not have that shape; the caller then shows the whole message.
 */
export function actionFromHi(textHi: string | null | undefined, actionCode: string, hasDoBy: boolean): { action: string; doBy: string | null } | null {
  if (!textHi || textHi.startsWith('<')) return null
  const parts = sentencesHi(textHi)
  if (parts.length < 2) return null
  const body = parts.slice(1)
  const doBy = hasDoBy && body.length > 1 ? body.pop()! : null
  const action = actionCode === 'NO_ACTION' ? body[body.length - 1] : body[0]
  return action ? { action, doBy } : null
}

/** True when the Hindi text is real (not a sample placeholder). */
export function hasHindi(textHi: string | null | undefined): textHi is string {
  return Boolean(textHi && !textHi.startsWith('<') && /[\u0900-\u097F]/.test(textHi))
}
