# ReelUtha — Antigravity development brief

**Final design** Golden Branch (1/5) · Windows desktop · Local storage · Manual downloads

## Antigravity ko pehla prompt

> Is file ko ReelUtha ki final specification samjho. Saath wali ReelUtha-Preview.html kholo aur ReelUtha-Logo-Reference.png dekho. Sirf Golden Branch implement karo. Pehle working folder aur dependencies check karo, phir neeche diye gaye phases tarteeb se complete karo. Har phase ke tests chalao aur results record karo. Jo live test mumkin na ho usay pending likho aur baqi kaam jari rakho. Sample data ko production se alag rakho. App ki har visible string simple English mein aur mujhe progress Roman Urdu mein do. Aakhir mein working Windows build, source, setup guide aur test report do.

Yeh brief purane downloader plan ki jagah use karo. Agar sirf MD file mili hai to neeche tamam zaroori requirements di gayi hain. Preview visual reference hai. Is ke sample usernames, simulated folder picker, temporary history aur demo selection logic ko production implementation na samjho. Kisi ikhtilaf mein yeh brief follow karo.

## 1. Product aur final design

User apne laptop par multiple creators save karta hai. Har saved group ka aik main profile hota hai. Uski sub-profiles backup sources hain. User folder, groups aur har group ki video quantity chunta hai, phir **Download Latest Videos** dabata hai. App sirf is command par check kare. Background schedule ya automatic downloads shamil na karo.

- Top left par logo 03, cream rang ki hatheli par orange video tile aur play cutout. Saath **ReelUtha** ka wordmark, Reel cream aur Utha orange. Reference image ke screenshot number, edges aur controls logo ka hissa nahi. Clean scalable SVG aur Windows icon banao.
- Top center par chhota round orange download symbol, dono taraf static patli golden lines. Koi wave, animation, moving background, slogan ya hero heading nahi.
- Top right par folder icon, **Output folder**, selected path aur chevron. Pura control clickable ho.
- Agli line mein **Videos per profile** number input aur **Download Latest Videos** button saath hon. Default 1, sirf positive whole numbers. Count sab selected groups par aik jaisa apply ho. Helper text “Includes sub-profiles.”
- Neeche **Paste main profile link** aur **+ Add profile**. Uske baad **Profiles**, **Errors (n)**, **History**, **Select all**, **Deselect all** aur “3 of 4 selected”.
- Har main row mein checkbox, platform icon, nickname ya username, asal handle, platform aur tab, video title, status, sub-profile count aur chevron, phir **⋯**. Expand karne par indented, numbered sub-rows ko patli golden branch lines se joro. **+ Add sub-profile** group ke andar rakho. Selected source highlight karo. Collapsed view mein bhi “From @handle” dikhao.
- Palette background #291E18, surface #35271F, button #BC4616, cream #FFF2DE, gold #FFCC78, muted #D4BCA9. Segoe UI, 14px body, 12px secondary labels, rounded controls, readable contrast. Laptop par 1366×768 aur 125% scaling test karo. List scroll ho, actions reachable rahein.

## 2. Teen dots ka final interaction

**⋯ par usi row ke saath chhota floating menu khule.** Nayi window, naya page, center ka bara management panel ya list replace karna mana hai. List, selection, expanded rows aur scroll position apni jagah rahein.

1. Button ke right edge se aligned 220–250px wide dark popup, 4–8px gap. Neeche jagah kam ho to upar flip karo. Viewport ke andar rakho, list se clip na ho. Aik waqt mein aik menu.
2. Main menu mein **Edit nickname**, **Replace main profile**, **Delete main profile**, **Delete entire profile**. Sub menu mein **Edit nickname**, **Move up**, **Move down**, **Delete sub-profile**. Pehli aur aakhri position par unavailable action hide ya disable karo.
3. Edit aur confirmation bhi isi anchored popup mein compact rakho. Bahar click, dobara ⋯, Escape ya Cancel se band karo. Keyboard se options reachable hon. Escape par focus usi button ko wapas mile. Scroll par close ya reposition karo.
4. **Replace main profile** mein naya link validate hone ke baad hi purana badlo. Group ID, sub-profile order aur explicit nickname barqarar rahein. Nickname khaali ho to naye handle se display name banao.
5. **Delete main profile** par agar sub-profiles hain to user ko naya main choose karne do ya replacement link do. Baqi subs ka order barqarar rakho. Koi sub na ho to replacement ya explicit group deletion ka choice do. Kisi sub ko chupke se promote na karo.
6. **Delete entire profile** main aur tamam sub-links ki configuration hataye. **Delete sub-profile** sirf wohi link hataye. Delete se pehle exact naam aur asar dikhao, phir **Cancel** / **Delete**. Downloaded files aur global history dono hamesha barqarar rahein.

## 3. Profiles aur platform rules

- **Profile link** zaroori, **Nickname (optional)** main aur sub dono ke liye. Khaali ho to actual social username. User ka diya naam aur verified handle alag save karo. Multiple sub-profiles par fixed limit na lagao. Naya source list ke end mein aaye. Reordering restart ke baad bhi yaad rahe.
- Sirf main rows par group selection checkbox ho. Select all / Deselect all tamam saved groups par apply hon. Zero selection par download disabled. Unselected groups ki listing ya download na karo. Run start par selection, folder, quantity aur source order ka snapshot lo.
- **YouTube** mein exact supplied tab hard boundary hai. /videos sirf normal videos. /shorts sirf Shorts. Doosre tab ka title, notification, count, fallback, history suggestion ya error mat dikhao. Yeh rule main aur sub dono par hai. Bare channel URL par **Choose a tab** ke saath **Videos** ya **Shorts** chuna kar scoped URL save karo. Same channel ke alag tabs alag sources hain. Redirect se tab badle to stop with “Could not verify this tab.” Duration se tab guess na karo.
- **Instagram** aur **TikTok** public permitted video posts ke liye alag adapters. Explicit Reels URL ho to Reels scope rakho. Images, live, scheduled, unavailable aur restricted posts skip karo. Facebook excluded. Snapchat Spotlight optional last phase, tabhi enable jab test pass ho.
- yt-dlp mein Instagram profile listing unreliable ho sakti hai. Instaloader ya permitted API ko test karo. Profile listing aur individual download ki support alag verify karo. Direct link ko profile support ka substitute na dikhao. Access failure ko “No new video” na bolo. Private access ya restrictions bypass na karo.

## 4. Download priority aur uniqueness

**N har main group ka total hai.** Main + sab subs mil kar zyada se zyada N successful files. Har sub ke liye alag N nahi. Group ki kami kisi doosre group se poori nahi hogi.

1. Har source ke liye stable platform media ID, canonical URL, original title/caption, actual publish time, source aur tab record karo. Pinned position ko latest na samjho. Har source ko publish time descending mein dekho. Ties ke liye stable media ID use karo.
2. **New ka proposed default** pehli successful check par har source ki newest eligible video ko new samjho. Baqi older pool mein rahein. Baad mein pichli successful source scan ke baad publish huin videos new hain. Same timestamp wali IDs bhi track karo. Agar source scan nahi hua ya fail hua to uska checkpoint aage na barhao. Jo new item quantity ki wajah se reh gaya woh agle run mein pending new rahe.
3. Pehle main ki new, unused videos se slots bharo. Kami ho to sub 1 ki new videos, phir sub 2 aur isi tarteeb se. N poora hote hi ruk jao. N=1 par main mein new video mil jaye to kisi sub se download na karo.
4. Agar slots baqi hain aur kisi source mein new eligible item nahi bacha, tab tamam allowed sources ki purani unused videos ko **asal publish time** se mila kar newest first lo. Tie mein main phir sub order. Agar main par old aur sub par new hai to sub ki new pehle. Pagination zaroorat ke mutabiq jari rakho. Pehle page ke duplicates se library exhausted assume na karo.
5. Global database unique key **(platform, media_id)** ho. Username, title, filename ya nickname ko ID na banao. Same post ke short URLs aur doosre group mein repeat links ko deduplicate karo. Concurrent queue ke liye atomic reservation, failure par release. Downloaded files ka SHA-256 identical bytes ko bhi pakre. Different encodes ke cross-platform reposts ki perfect detection ka claim na karo.
6. Download fail ho to temporary problem par do limited retries, phir agla eligible candidate try karo. Failed file quota ya history mein success count na ho. Source unreachable ho to visible warning aur retry do. Usay empty ya exhausted mark na karo. Older fallback ke liye source listing incomplete ho to partial result saaf dikhao.
7. Agar N=3 aur 2 hi milin, dono save karo aur **Only 2 of 3 videos available** dikhao. Zero unused par **No unused videos. Update this profile.** Errors mein group name, actual source, reason, **Retry** aur **Update profile** do. Error count unresolved groups ka ho. Successful retry par clear karo. Run complete hone par future run ki guessed errors na banao.

### Misal

Lahore Diary ke main par 0 new aur 2 old, sub 1 par 2 new, sub 2 par 1 new hain. Har row fresh test history se shuru hoti hai.

| N | Expected result |
|---|---|
| 1 | Sirf sub 1 ki newest new video |
| 3 | Sub 1 ki dono, phir sub 2 ki aik |
| 4 | Teenon new ke baad newest unused old video |
| 6 | Paanch unique files aur partial result 5 of 6 |

## 5. Output folder aur filenames

- **Output folder** click karne par asli Windows folder chooser khule. Electron main process mein dialog.showOpenDialog with openDirectory use karo. User koi accessible folder choose ya create kar sake. File picker ya preset dropdown nahi. Cancel par purana folder barqarar rahe. Folder restart par yaad rahe.
- Har file ka path **Selected folder / Main display name / Original video title.ext** ho. Sub se download par bhi main ka folder use karo. Misal **D:/Videos/Lahore Diary/Lahore ki shaam.mp4**. Sub ke username ka extra folder na banao.
- YouTube par original title, Instagram/TikTok par original post caption. Missing ho to available title, warna platform aur media ID. Unicode, spaces, hashtags aur emoji bachao. Windows invalid characters, reserved names, trailing dots, path traversal aur long paths safely handle karo. Full original title history mein rakho.
- Same title aur different IDs par filename mein short ID lagao. Same normalized main names par user ko distinct nickname choose karne do. Kabhi overwrite na karo. Rename ya folder change ke baad future files nayi location mein, purani files untouched. History global rahe.
- Pehle staging file, FFmpeg merge, FFprobe se video aur expected audio verify, phir atomic final move. MP4 prefer karo, extension actual format ki ho. Crash recovery mein completed move ko reconcile karo. Missing space, permission aur disconnected drive ke liye clear errors do.
- **History** mein group, actual source handle, source tab, title, media ID, saved time, path aur **Open folder**. Progress aur Stop control rakho. Double-click se doosra run na bane.

## 6. Suggested Windows implementation

React + TypeScript + CSS aur Electron shell. Python 3.12 worker, yt-dlp with default extras, yt-dlp-ejs, Deno, FFmpeg, FFprobe, SQLite. Instaloader optional after tests. Python worker ko PyInstaller se bundle karo, desktop package electron-builder se. Versions tested setup ke baad pin karo.

- Renderer ko filesystem ya shell ka direct access na do. Narrow preload API, context isolation, validated IPC aur structured messages use karo. Profile URLs supported HTTPS hosts tak limited rakho. User input ko shell commands mein concatenate na karo.
- SQLite mein groups, ordered sources, scope/checkpoints, pending items, settings, jobs, downloads aur errors alag rakho. History ko group deletion se cascade-delete na karna. Database app updates ke baad persist kare.
- UI mein sample profiles production launch par load na hon. Automated tests ke liye fixture mode alag rakho. Actual app ka first launch empty state aur folder selection ke saath ho.

## 7. Development phases aur acceptance tests

| Phase | Kaam | Pass kab hoga |
|---|---|---|
| 1 | Source feasibility | Permitted profiles par YouTube dono tabs, TikTok aur Instagram listing, publish time, caption aur single download alag test hon. Unsupported ya pending checks documented hon. |
| 2 | Golden Branch desktop UI | Logo, static lines, tabs, selection, quantity, native folder chooser aur anchored ⋯ menu kaam karein. Bottom row popup upar khule. Escape se selection aur scroll na badlein. |
| 3 | Profile management | Add, nickname fallback, 4+ subs, reorder, replace, promote, cancel delete aur full delete restart ke baad verify hon. Files aur history safe rahein. |
| 4 | Selection engine | Upar wali table ke tests, main new vs sub new, pinned item, older pool ka globally newest sub, identical IDs, retry, unselected groups aur tab isolation pass hon. |
| 5 | Download aur storage | Real allowed video main aur sub se sahi folder mein aaye. Duplicate run, same titles, Urdu captions, interruption, partial success, exhausted history aur permission errors test hon. |
| 6 | Packaging | Clean Windows laptop par Python install kiye baghair app launch aur allowed download chale. Installer, source, user guide, tested versions, known limits aur test report do. |
| 7 | Optional Snapchat | Sirf verified Spotlight features enable karo. Baqi platforms ke regression tests dobara chalao. |

## 8. Technical references

- [yt-dlp dependencies](https://github.com/yt-dlp/yt-dlp#dependencies)
- [Platform support list](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)
- [Instaloader profile methods](https://instaloader.github.io/module/structures.html#instaloader.Profile.get_reels)
- [Electron native folder dialog](https://www.electronjs.org/docs/latest/api/dialog)
