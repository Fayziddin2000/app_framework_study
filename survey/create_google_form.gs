/**
 * Mobil dasturchilar so'rovnomasini Google Forms'da avtomatik yaratadi.
 *
 * Ishlatish:
 *   1. https://script.google.com saytini oching -> "New project".
 *   2. Ichidagi kodni o'chirib, shu faylni to'liq joylashtiring.
 *   3. Yuqoridagi menyuda "createSurvey" funksiyasi tanlanganini tekshiring
 *      va "Run" tugmasini bosing.
 *   4. Google ruxsat so'raydi ("Review permissions" -> akkauntingiz ->
 *      "Advanced" -> "Go to ... (unsafe)" -> "Allow"). Skript faqat
 *      sizning Drive'ingizda yangi forma yaratadi.
 *   5. "Execution log" oynasida ikki havola chiqadi: tahrirlash havolasi
 *      va dasturchilarga yuboriladigan havola.
 */
function createSurvey() {
  var form = FormApp.create("O'zbekistonda mobil ilovalar qanday texnologiyalarda yoziladi?");
  form.setDescription(
    "Bu so'rovnoma O'zbekistonda yaratilgan Android ilovalari bo'yicha ilmiy tadqiqotning " +
    "bir qismi (muallif: Fayziddin Buriyev, mustaqil tadqiqotchi). Savollarga javob berish " +
    "ixtiyoriy va anonim: ism, email yoki kompaniya nomi so'ralmaydi. Javoblar faqat " +
    "umumlashtirilgan holda (foizlar va iqtiboslar sifatida, kimligingizni bildirmasdan) " +
    "ilmiy maqolada e'lon qilinadi. Istalgan savolni o'tkazib yuborishingiz mumkin. " +
    "Davom etish orqali shu shartlarga rozilik bildirasiz. To'ldirish 5-7 daqiqa oladi.");
  form.setCollectEmail(false);
  form.setLimitOneResponsePerUser(false); // true bo'lsa, Google'ga kirish talab qilinadi
  form.setProgressBar(true);
  form.setConfirmationMessage("Rahmat! Javoblaringiz qabul qilindi. Iloji bo'lsa, " +
    "so'rovnomani boshqa mobil dasturchi tanishlaringizga ham yuboring.");

  function single(title, choices, other) {
    var it = form.addMultipleChoiceItem().setTitle(title).setChoiceValues(choices);
    if (other) it.showOtherOption(true);
    return it;
  }
  function multi(title, choices, other) {
    var it = form.addCheckboxItem().setTitle(title).setChoiceValues(choices);
    if (other) it.showOtherOption(true);
    return it;
  }
  function grid(title, help, rows) {
    return form.addGridItem().setTitle(title).setHelpText(help)
      .setRows(rows).setColumns(["1", "2", "3", "4", "5"]);
  }

  // ---------- 1-bo'lim ----------
  form.addSectionHeaderItem().setTitle("1-bo'lim. O'zingiz haqingizda");

  single("1. Hozirgi asosiy rolingiz?", [
    "Flutter dasturchi",
    "Android (Kotlin/Java) dasturchi",
    "iOS (Swift) dasturchi",
    "React Native dasturchi",
    "Mobil jamoa rahbari / arxitektor"], true);

  single("2. Mobil dasturlashdagi tajribangiz?", [
    "1 yildan kam", "1–2 yil", "3–5 yil", "6–9 yil", "10 yil va undan ko'p"]);

  single("3. Qanday tashkilotda ishlaysiz?", [
    "O'z mahsulotini yaratadigan kompaniya (product)",
    "Buyurtma asosida ishlaydigan studiya (outsourcing / outstaff)",
    "Bank yoki moliya tashkiloti",
    "Davlat tashkiloti yoki davlat buyurtmalari bilan ishlovchi kompaniya",
    "Startap",
    "Frilanser"], true);

  single("4. Kompaniyangizdagi mobil jamoa hajmi (Android va iOS dasturchilari birgalikda)?", [
    "Faqat men", "2–3 kishi", "4–9 kishi", "10–29 kishi", "30 va undan ko'p"]);

  multi("5. Oxirgi 2 yilda qaysi texnologiyalarda ilova chiqargansiz (production)?", [
    "Flutter",
    "Native Android (Kotlin / Java)",
    "Native iOS (Swift / Objective-C)",
    "React Native",
    "Kotlin Multiplatform / Compose Multiplatform",
    ".NET MAUI / Xamarin",
    "Web (Cordova, Capacitor, PWA)",
    "Unity yoki boshqa o'yin dvigateli"]);

  multi("6. Mobil dasturlashni asosan qayerda o'rgangansiz?", [
    "Xususiy o'quv markazida (kurslarda)",
    "Universitetda",
    "Mustaqil ravishda (YouTube, hujjatlar, onlayn kurslar)",
    "Ishda, katta hamkasblardan"], true);

  // ---------- 2-bo'lim ----------
  form.addPageBreakItem().setTitle("2-bo'lim. Texnologiya tanlovi");

  single("7. Oxirgi loyihangizda texnologiyani asosan kim tanlagan?", [
    "Buyurtmachi (mijoz)",
    "Kompaniya rahbariyati yoki CTO",
    "Jamoa rahbari (team lead)",
    "Jamoa birgalikda",
    "O'zim",
    "Kompaniyada standart texnologiya bor edi"]);

  grid("8. Quyidagi sabablar O'zbekistonda Flutter tanlanishiga qanchalik ta'sir qiladi?",
    "1 = umuman ta'sir qilmaydi, 5 = juda kuchli ta'sir qiladi", [
    "Android va iOS uchun bitta kod",
    "Ishlab chiqish tezligi (masalan, hot reload)",
    "Loyiha narxining arzonligi",
    "Bozorda Flutter dasturchilarni topish osonligi",
    "Flutter bo'yicha mahalliy kurslarning ko'pligi",
    "Ikkala platformada bir xil dizayn",
    "Ilovalarning ko'pi oddiy (formalar, ro'yxatlar), unumdorlik yetarli",
    "Buyurtmachining talabi",
    "Jamoaning avvalgi tajribasi",
    "Kichik jamoa ikki platformani alohida qila olmaydi"]);

  grid("9. Quyidagi sabablar ilovani native (Kotlin / Swift) yozishga qanchalik ta'sir qiladi?",
    "1 = umuman ta'sir qilmaydi, 5 = juda kuchli ta'sir qiladi", [
    "Yuqori unumdorlik (performance)",
    "Platformaning barcha imkoniyatlaridan to'liq foydalanish",
    "Xavfsizlik talablari (bank, to'lov tizimlari)",
    "Kerakli SDK'lar faqat native uchun mavjud (biometrik identifikatsiya, to'lov yoki xarita SDK'lari)",
    "Katta jamoa ikki platformani alohida ushlab tura oladi",
    "Eski kod bazasi native'da yozilgan",
    "Ilova hajmining kichikligi",
    "Google / Apple'ning yangi imkoniyatlari darhol ishlaydi"]);

  single("10. O'zbekistonda qaysi dasturchini topish osonroq?", [
    "Flutter dasturchini topish ancha oson",
    "Flutter dasturchini topish biroz oson",
    "Farqi yo'q",
    "Native dasturchini topish biroz oson",
    "Native dasturchini topish ancha oson",
    "Bilmayman"]);

  single("11. Sizningcha, bir xil tajribada kimning maoshi yuqoriroq?", [
    "Flutter dasturchining",
    "Native Android dasturchining",
    "Native iOS dasturchining",
    "Farqi yo'q",
    "Bilmayman"]);

  form.addParagraphTextItem().setTitle(
    "12. Tadqiqotda O'zbek ilovalarining ~45% i Flutter'da yozilgani aniqlandi, lekin eng ko'p " +
    "o'rnatilgan ilovalar (banklar, yirik marketpleyslar) asosan native ekan. Sizningcha, " +
    "buning sababi nima?");

  // ---------- 3-bo'lim ----------
  form.addPageBreakItem().setTitle("3-bo'lim. Flutter loyihalari haqida")
    .setHelpText("Flutter ishlatmagan bo'lsangiz, bu bo'limni o'tkazib yuboring.");

  multi("13. Production'da qaysi state management'dan foydalanasiz?", [
    "BLoC / Cubit", "Provider", "Riverpod", "GetX", "MobX", "Redux",
    "Faqat setState / ValueNotifier"], true);

  form.addTextItem().setTitle("14. Asosiy state management'ni nima uchun tanlagansiz?");

  single("15. Release build'larda --obfuscate ishlatasizmi?", [
    "Ha, har doim",
    "Ba'zan (loyihaga qarab)",
    "Yo'q",
    "Bu nima ekanini bilmayman"]);

  multi("16. Flutter bilan ishlashda eng katta muammo nima?", [
    "Native SDK'larni ulash (platform channels)",
    "Ilova hajmi",
    "Unumdorlik (performance)",
    "Paketlarning sifati yoki eskirgani",
    "iOS bilan bog'liq muammolar",
    "Flutter / Dart yangilanishlari",
    "Muammo yo'q"], true);

  // ---------- 4-bo'lim ----------
  form.addPageBreakItem().setTitle("4-bo'lim. Yakun");
  form.addParagraphTextItem().setTitle("17. Yana qo'shimcha fikringiz bormi?");

  // 2025-yildan API orqali yaratilgan formalar ba'zan "nashr qilinmagan" holda bo'ladi.
  if (typeof form.setPublished === "function") {
    form.setPublished(true);
  }

  Logger.log("Tahrirlash havolasi (faqat siz uchun): " + form.getEditUrl());
  Logger.log("Dasturchilarga yuboriladigan havola: " + form.getPublishedUrl());
}
