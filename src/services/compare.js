// src/services/compare.js
// Line-by-line status for the Android source and the generated Swift.
// These are pattern checks, not a compiler: "ok" means no known problem was found.

const BLOCKED = [ // no automatic iOS equivalent
    /\bR\.(layout|id|string|drawable)\b/, /(?<![\w./])androidx?\.[a-z]/, /\bfindViewById\b/, /\b(Mutable)?LiveData\b/,
    /\bBundle\b/, /\bBroadcastReceiver\b/, /\bContentProvider\b/, /\b(extends|implements)\b.*\bService\b/,
    /\bWorkManager\b/, /\b(AsyncTask|DaggerActivity|FragmentManager|ProgressDialog)\b/,
]
const REVIEW = [ // converts partly, a person should check it
    /\b(Intent|Context|Toast|SharedPreferences|startActivity)\b/, /@(Inject|Provides|Module|Dao|Entity|Query)\b/,
    /\b(RecyclerView|ListView|GridView|ConstraintLayout)\b/, /app:layout_constraint/, /android:onClick/, /TODO/,
]
const KNOWN_TAGS = /^(layout|data|variable|import|requestFocus|merge|LinearLayout|ConstraintLayout|RelativeLayout|FrameLayout|CoordinatorLayout|ScrollView|NestedScrollView|CardView|MaterialCardView|Toolbar|MaterialToolbar|AppBarLayout|BottomNavigationView|TabLayout|TextView|MaterialTextView|AppCompatTextView|EditText|TextInputEditText|TextInputLayout|AutoCompleteTextView|Button|MaterialButton|AppCompatButton|ImageButton|FloatingActionButton|Switch|SwitchCompat|SwitchMaterial|CheckBox|ToggleButton|RadioButton|SeekBar|Slider|ProgressBar|CircularProgressIndicator|LinearProgressIndicator|ImageView|ShapeableImageView|CircleImageView|RecyclerView|ListView|GridView|View|Space)$/

const shortTag = (name) => name.split('.').pop()

function markLines(code, judge) {
    let inComment = false
    return (code || '').split('\n').map((text) => {
        const t = text.trim()
        const opens = t.startsWith('/*') || t.startsWith('<!--')
        if (inComment || opens) {
            inComment = !(t.includes('*/') || t.includes('-->'))
            return { text, status: 'none' }
        }
        if (!t || t.startsWith('//') || /^[{}()[\];,<>/?]+$/.test(t) || /^(package|import)\s/.test(t) || t.startsWith('<?xml')) {
            return { text, status: 'none' }
        }
        return { text, status: judge(t) }
    })
}

export function markAndroid(source, swift = '') {
    const carried = new Set(swift.split('\n').map((l) => l.trim()).filter((l) => l.endsWith(';')))
    return markLines(source, (t) => {
        const tag = t.match(/^<([A-Za-z][\w.]*)/)
        if (tag && !KNOWN_TAGS.test(shortTag(tag[1]))) return 'blocked'
        if (carried.has(t) || BLOCKED.some((p) => p.test(t))) return 'blocked'
        return REVIEW.some((p) => p.test(t)) ? 'review' : 'ok'
    })
}

export function markSwift(swift, source = '') {
    const original = new Set(source.split('\n').map((l) => l.trim()))
    return markLines(swift, (t) => {
        const stillJava = t.endsWith(';') && original.has(t)
        if (stillJava || /@Override|\bR\.(layout|id)\b|\bfindViewById\b|LiveData|Component"\)|^(public|private|protected) (static |final )*[A-Z]\w*.*;$/.test(t)) {
            return 'blocked'
        }
        return /TODO|Row \\\(|XML Parse Error/.test(t) ? 'review' : 'ok'
    })
}

export const countStatus = (lines) =>
    lines.reduce((acc, l) => ({ ...acc, [l.status]: (acc[l.status] || 0) + 1 }), { ok: 0, review: 0, blocked: 0 })

// ---------- Android screen ----------
export const ELEMENT_KINDS = [
    ['Text', /^(TextView|MaterialTextView|AppCompatTextView)$/, 'Text'],
    ['Input field', /^(EditText|TextInputEditText|AutoCompleteTextView)$/, 'TextField'],
    ['Button', /^(Button|MaterialButton|AppCompatButton|ImageButton|FloatingActionButton)$/, 'Button'],
    ['Switch or checkbox', /^(Switch|SwitchCompat|SwitchMaterial|CheckBox|ToggleButton|RadioButton)$/, 'Toggle'],
    ['Image', /^(ImageView|ShapeableImageView|CircleImageView)$/, 'Image'],
    ['List', /^(RecyclerView|ListView|GridView)$/, 'List'],
    ['Slider', /^(SeekBar|Slider)$/, 'Slider'],
    ['Progress', /^(ProgressBar|CircularProgressIndicator|LinearProgressIndicator)$/, 'ProgressView'],
]

export function parseLayout(xml) {
    if (!xml || !xml.trim().startsWith('<')) return null
    const doc = new DOMParser().parseFromString(xml.trim(), 'text/xml')
    if (doc.getElementsByTagName('parsererror').length) return null
    let root = doc.documentElement
    if (root.tagName === 'layout') root = [...root.children].find((c) => c.tagName !== 'data') || root
    return root.tagName === 'resources' ? null : root
}

export function parseStrings(files) {
    const strings = {}
    files.forEach((f) => {
        const xml = f.original_code || f.content || ''
        if (!xml.includes('<string ')) return
        for (const m of xml.matchAll(/<string\s+name="([^"]+)"[^>]*>([\s\S]*?)<\/string>/g)) strings[m[1]] = m[2]
    })
    return strings
}

export function compareElements(androidRoot, iosTree) {
    const android = [androidRoot, ...androidRoot.getElementsByTagName('*')].map((n) => shortTag(n.tagName))
    const ios = []
    const walk = (n) => {
        if (!n) return
        // the mapper's placeholder for a custom view is not a real Text
        if (!(n.type === 'Text' && /^<.*> Component$/.test(n.text))) ios.push(n.type)
            ; (n.children || []).forEach(walk)
    }
    walk(iosTree)
    return ELEMENT_KINDS.map(([label, androidTag, iosType]) => ({
        label,
        android: android.filter((t) => androidTag.test(t)).length,
        ios: ios.filter((t) => t === iosType).length,
    })).filter((row) => row.android || row.ios)
}