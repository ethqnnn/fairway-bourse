// Confirmation emails to the person who filled in a form, in the site's colours and in their language.
// Used by api/notify/index.js. Files starting with an underscore are not served as their own route.

const LOOKUP = require('./_clubs.json');

const SITE = 'https://www.fairwaybourse.com';
const SYMBOL = { SG: 'S$', MY: 'RM', PH: '₱', TH: '฿', ID: 'Rp', VN: '₫' };
const C = { bond: '#1D5446', paper: '#F3F4F0', card: '#FFFFFF', ink: '#111916', muted: '#5B6560', faint: '#8A938E', rule: '#E3E5DF', frame: '#C9CDC5', seal: '#A8321C' };
const SERIF = "'Bodoni 72','Didot','Bodoni MT',Georgia,'Times New Roman',serif";
const SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,'Thonburi','Leelawadee UI','PingFang SC','Hiragino Sans','Apple SD Gothic Neo','Microsoft YaHei','Malgun Gothic',sans-serif";

const COPY = {
  fil: {
    owner_signups: { subject: 'Sinusubaybayan mo na ang {club}', heading: 'Sinusubaybayan mo na ang iyong membership',
      intro: 'Mag-e-email kami kapag gumalaw ang indicative price ng iyong {club} membership. Sinusuri ang mga presyo tuwing Lunes.', cta: 'Tingnan ang presyo sa {club} ngayong linggo' },
    sale_reports: { subject: 'Salamat sa pag-ulat ng iyong benta sa {club}', heading: 'Salamat sa pag-ulat ng benta',
      intro: 'Sinusuri namin ang bawat ulat laban sa talaan ng paglilipat ng club bago ito isama sa index. Ipapakita ito bilang sold price na buwan lang ang nakasaad. Hindi kailanman ilalathala ang iyong pangalan, email at numero ng membership.', cta: 'Tingnan ang presyo sa {club}' },
    broker_claims: { subject: 'Natanggap namin ang iyong broker profile claim', heading: 'Natanggap ang iyong profile claim',
      intro: 'Mag-e-email kami sa loob ng dalawang araw ng trabaho para ma-verify ang iyong detalye. Pagkatapos noon, nakapangalan sa iyo ang mga listing na dala mo at diretso sa iyo ang mga tanong.', cta: 'Tingnan ang pahina para sa broker' },
    contact_messages: { subject: 'Natanggap namin ang iyong mensahe', heading: 'Salamat, natanggap namin ang iyong mensahe',
      intro: 'May taong nagbabasa ng bawat mensahe, at karaniwang sumasagot kami sa loob ng dalawang araw ng trabaho. Narito ang kopya ng iyong ipinadala.', cta: 'Bumalik sa presyo ngayong linggo' },
    details: 'Iyong detalye',
    labels: { club: 'Club', membership: 'Membership', price: 'Presyo', sold_month: 'Buwan ng benta', includes_transfer_fee: 'Kasama ang transfer fee',
      role: 'Ikaw ang', intent: 'Balak magbenta', firm: 'Kumpanya', clubs: 'Mga club na hawak mo', topic: 'Tungkol sa', message: 'Mensahe' },
    footer: 'Natanggap mo ang email na ito dahil gumamit ka ng form sa fairwaybourse.com. Ginagamit lang namin ang iyong email para rito at hindi kailanman ibinabahagi. May tanong? Sumagot lang sa email na ito.',
    disclaimer: 'Ang Fairway Bourse ay gabay sa presyo, hindi broker. Walang kaugnayan sa anumang club.',
  },
  ms: {
    owner_signups: { subject: 'Anda kini menjejak {club}', heading: 'Anda kini menjejak keahlian anda',
      intro: 'Kami akan menghantar e-mel apabila harga indikatif keahlian {club} anda berubah. Harga disemak setiap Isnin.', cta: 'Lihat harga {club} minggu ini' },
    sale_reports: { subject: 'Terima kasih kerana melaporkan jualan {club} anda', heading: 'Terima kasih kerana melaporkan jualan',
      intro: 'Kami menyemak setiap laporan dengan rekod pindah milik kelab sebelum ia dimasukkan ke dalam indeks. Ia dipaparkan sebagai harga jualan dengan bulan sahaja. Nama, e-mel dan nombor keahlian anda tidak pernah diterbitkan.', cta: 'Lihat harga {club}' },
    broker_claims: { subject: 'Kami telah menerima tuntutan profil broker anda', heading: 'Tuntutan profil anda telah diterima',
      intro: 'Kami akan menghantar e-mel dalam dua hari bekerja untuk mengesahkan butiran anda. Selepas itu, nama anda dipaparkan pada iklan yang anda bawa dan pertanyaan terus kepada anda.', cta: 'Lihat halaman broker' },
    contact_messages: { subject: 'Kami telah menerima mesej anda', heading: 'Terima kasih, mesej anda telah diterima',
      intro: 'Setiap mesej dibaca oleh manusia, dan kami biasanya membalas dalam dua hari bekerja. Berikut salinan apa yang anda hantar.', cta: 'Kembali ke harga minggu ini' },
    details: 'Butiran anda',
    labels: { club: 'Kelab', membership: 'Keahlian', price: 'Harga', sold_month: 'Bulan dijual', includes_transfer_fee: 'Termasuk yuran pindah milik',
      role: 'Anda ialah', intent: 'Bercadang menjual', firm: 'Firma', clubs: 'Kelab yang anda liputi', topic: 'Tentang', message: 'Mesej' },
    footer: 'Anda menerima e-mel ini kerana anda menggunakan borang di fairwaybourse.com. Kami hanya menggunakan e-mel anda untuk tujuan ini dan tidak pernah berkongsinya. Ada soalan? Balas sahaja e-mel ini.',
    disclaimer: 'Fairway Bourse ialah panduan harga, bukan broker. Tidak bergabung dengan mana-mana kelab.',
  },
  id: {
    owner_signups: { subject: 'Anda kini memantau {club}', heading: 'Anda kini memantau keanggotaan Anda',
      intro: 'Kami akan mengirim email saat harga indikatif keanggotaan {club} Anda berubah. Harga diperiksa setiap Senin.', cta: 'Lihat harga {club} minggu ini' },
    sale_reports: { subject: 'Terima kasih telah melaporkan penjualan {club} Anda', heading: 'Terima kasih telah melaporkan penjualan',
      intro: 'Kami memeriksa setiap laporan dengan catatan pengalihan klub sebelum dimasukkan ke indeks. Laporan ditampilkan sebagai harga terjual dengan bulannya saja. Nama, email, dan nomor keanggotaan Anda tidak pernah diterbitkan.', cta: 'Lihat harga {club}' },
    broker_claims: { subject: 'Kami telah menerima klaim profil broker Anda', heading: 'Klaim profil Anda sudah kami terima',
      intro: 'Kami akan mengirim email dalam dua hari kerja untuk memverifikasi data Anda. Setelah itu, nama Anda tampil di iklan yang Anda bawa dan pertanyaan langsung dikirim kepada Anda.', cta: 'Lihat halaman broker' },
    contact_messages: { subject: 'Kami telah menerima pesan Anda', heading: 'Terima kasih, pesan Anda sudah kami terima',
      intro: 'Setiap pesan dibaca oleh manusia, dan kami biasanya membalas dalam dua hari kerja. Berikut salinan pesan yang Anda kirim.', cta: 'Kembali ke harga minggu ini' },
    details: 'Data Anda',
    labels: { club: 'Klub', membership: 'Keanggotaan', price: 'Harga', sold_month: 'Bulan terjual', includes_transfer_fee: 'Termasuk biaya pengalihan',
      role: 'Anda adalah', intent: 'Berencana menjual', firm: 'Perusahaan', clubs: 'Klub yang Anda tangani', topic: 'Tentang', message: 'Pesan' },
    footer: 'Anda menerima email ini karena menggunakan formulir di fairwaybourse.com. Kami hanya memakai email Anda untuk keperluan ini dan tidak pernah membagikannya. Ada pertanyaan? Balas saja email ini.',
    disclaimer: 'Fairway Bourse adalah panduan harga, bukan broker. Tidak berafiliasi dengan klub mana pun.',
  },
  th: {
    owner_signups: { subject: 'คุณเริ่มติดตาม {club} แล้ว', heading: 'คุณเริ่มติดตามสมาชิกภาพของคุณแล้ว',
      intro: 'เราจะส่งอีเมลถึงคุณเมื่อราคาอ้างอิงของสมาชิกภาพ {club} ของคุณเปลี่ยน ราคาตรวจสอบทุกวันจันทร์', cta: 'ดูราคา {club} สัปดาห์นี้' },
    sale_reports: { subject: 'ขอบคุณที่แจ้งการขาย {club} ของคุณ', heading: 'ขอบคุณที่แจ้งการขาย',
      intro: 'เราตรวจสอบทุกรายงานกับบันทึกการโอนของสโมสรก่อนนำเข้าดัชนี จะแสดงเป็นราคาที่ขายได้โดยระบุเพียงเดือน ชื่อ อีเมล และหมายเลขสมาชิกของคุณจะไม่ถูกเผยแพร่', cta: 'ดูราคา {club}' },
    broker_claims: { subject: 'เราได้รับคำขอโปรไฟล์นายหน้าของคุณแล้ว', heading: 'ได้รับคำขอโปรไฟล์ของคุณแล้ว',
      intro: 'เราจะส่งอีเมลภายในสองวันทำการเพื่อยืนยันข้อมูลของคุณ เมื่อยืนยันแล้ว ชื่อของคุณจะอยู่บนประกาศที่คุณนำมา และคำถามจะส่งถึงคุณโดยตรง', cta: 'ดูหน้าสำหรับนายหน้า' },
    contact_messages: { subject: 'เราได้รับข้อความของคุณแล้ว', heading: 'ขอบคุณ เราได้รับข้อความของคุณแล้ว',
      intro: 'ทุกข้อความมีคนอ่าน และโดยปกติเราตอบกลับภายในสองวันทำการ นี่คือสำเนาสิ่งที่คุณส่งมา', cta: 'กลับไปที่ราคาสัปดาห์นี้' },
    details: 'ข้อมูลที่คุณส่ง',
    labels: { club: 'สโมสร', membership: 'สมาชิกภาพ', price: 'ราคา', sold_month: 'เดือนที่ขาย', includes_transfer_fee: 'รวมค่าธรรมเนียมการโอน',
      role: 'คุณเป็น', intent: 'แผนการขาย', firm: 'บริษัท', clubs: 'สโมสรที่คุณดูแล', topic: 'เรื่อง', message: 'ข้อความ' },
    footer: 'คุณได้รับอีเมลนี้เพราะคุณกรอกแบบฟอร์มบน fairwaybourse.com เราใช้อีเมลของคุณเพื่อเรื่องนี้เท่านั้นและไม่แบ่งปันให้ใคร มีคำถามไหม ตอบกลับอีเมลนี้ได้เลย',
    disclaimer: 'Fairway Bourse เป็นแหล่งข้อมูลราคา ไม่ใช่นายหน้า ไม่มีส่วนเกี่ยวข้องกับสโมสรใด',
  },
  vi: {
    owner_signups: { subject: 'Bạn đang theo dõi {club}', heading: 'Bạn đang theo dõi thẻ hội viên của mình',
      intro: 'Chúng tôi sẽ gửi email khi giá tham khảo của thẻ hội viên {club} của bạn thay đổi. Giá được kiểm tra mỗi thứ Hai.', cta: 'Xem giá {club} tuần này' },
    sale_reports: { subject: 'Cảm ơn bạn đã báo giao dịch {club}', heading: 'Cảm ơn bạn đã báo giao dịch',
      intro: 'Chúng tôi đối chiếu mọi báo cáo với hồ sơ chuyển nhượng của câu lạc bộ trước khi đưa vào chỉ số. Giao dịch được hiển thị là giá đã bán, chỉ ghi tháng. Tên, email và số thẻ hội viên của bạn không bao giờ được công bố.', cta: 'Xem giá {club}' },
    broker_claims: { subject: 'Chúng tôi đã nhận yêu cầu hồ sơ nhà môi giới của bạn', heading: 'Đã nhận yêu cầu hồ sơ của bạn',
      intro: 'Chúng tôi sẽ gửi email trong hai ngày làm việc để xác minh thông tin của bạn. Sau đó, tên bạn sẽ hiện trên các tin rao bạn mang đến và yêu cầu liên hệ gửi thẳng cho bạn.', cta: 'Xem trang dành cho nhà môi giới' },
    contact_messages: { subject: 'Chúng tôi đã nhận tin nhắn của bạn', heading: 'Cảm ơn, chúng tôi đã nhận tin nhắn của bạn',
      intro: 'Mọi tin nhắn đều có người đọc, và chúng tôi thường trả lời trong hai ngày làm việc. Đây là bản sao nội dung bạn đã gửi.', cta: 'Quay lại giá tuần này' },
    details: 'Thông tin bạn gửi',
    labels: { club: 'Câu lạc bộ', membership: 'Thẻ hội viên', price: 'Giá', sold_month: 'Tháng bán', includes_transfer_fee: 'Đã gồm phí chuyển nhượng',
      role: 'Bạn là', intent: 'Dự định bán', firm: 'Công ty', clubs: 'Câu lạc bộ bạn phụ trách', topic: 'Chủ đề', message: 'Tin nhắn' },
    footer: 'Bạn nhận email này vì đã dùng một biểu mẫu trên fairwaybourse.com. Chúng tôi chỉ dùng email của bạn cho việc này và không bao giờ chia sẻ. Có câu hỏi? Chỉ cần trả lời email này.',
    disclaimer: 'Fairway Bourse là trang tham khảo giá, không phải nhà môi giới. Không liên kết với bất kỳ câu lạc bộ nào.',
  },
  en: {
    owner_signups: { subject: "You're tracking {club}", heading: "You're tracking your membership",
      intro: "We'll email you when the indicative price for your {club} membership moves. Prices are checked every Monday.", cta: "See this week's {club} prices" },
    sale_reports: { subject: 'Thanks for reporting your {club} sale', heading: 'Thank you for reporting a sale',
      intro: "We check every report against the club's transfer records before it goes into the index. It appears as a sold price with the month only. Your name, email and membership number are never published.", cta: 'See {club} prices' },
    broker_claims: { subject: "We've received your broker profile claim", heading: 'Your profile claim is in',
      intro: "We'll email you within two working days to verify your details. Once that's done, your name goes on the listings you bring and enquiries come straight to you.", cta: 'See the broker page' },
    contact_messages: { subject: "We've got your message", heading: "Thanks, we've got your message",
      intro: 'A person reads every message, and we usually reply within two working days. Here is a copy of what you sent.', cta: "Back to this week's prices" },
    details: 'Your details',
    labels: { club: 'Club', membership: 'Membership', price: 'Price', sold_month: 'Month sold', includes_transfer_fee: 'Includes the transfer fee',
      role: 'You were the', intent: 'Thinking of selling', firm: 'Firm', clubs: 'Clubs you cover', topic: 'About', message: 'Message' },
    footer: "You're getting this email because you used a form on fairwaybourse.com. We only use your email for this and never share it. Questions? Just reply to this email.",
    disclaimer: 'Fairway Bourse is a price guide, not a broker. Not affiliated with any club.',
  },
  zh: {
    owner_signups: { subject: '您已开始追踪{club}', heading: '您已开始追踪您的会籍',
      intro: '当您的{club}会籍参考价出现变动时，我们会发邮件通知您。价格每周一核对更新。', cta: '查看{club}本周价格' },
    sale_reports: { subject: '感谢您报告{club}的成交价', heading: '感谢您报告成交价',
      intro: '每一份报告在纳入指数前，我们都会与俱乐部的转让记录核对。它将以成交价的形式出现，只显示月份。您的姓名、邮箱和会员编号绝不公开。', cta: '查看{club}价格' },
    broker_claims: { subject: '我们已收到您的经纪资料认领', heading: '已收到您的资料认领',
      intro: '我们会在两个工作日内发邮件核实您的资料。核实后，您带来的挂牌会署上您的名字，询问也会直接发给您。', cta: '查看经纪专区' },
    contact_messages: { subject: '我们已收到您的留言', heading: '谢谢，我们已收到您的留言',
      intro: '每条留言都由真人阅读，我们通常在两个工作日内回复。以下是您发送内容的副本。', cta: '返回本周价格' },
    details: '您提交的内容',
    labels: { club: '俱乐部', membership: '会籍', price: '价格', sold_month: '成交月份', includes_transfer_fee: '是否含转让费',
      role: '您的身份', intent: '是否考虑出售', firm: '公司', clubs: '负责的俱乐部', topic: '主题', message: '留言' },
    footer: '您收到这封邮件，是因为您在fairwaybourse.com上提交了表格。我们只会将您的邮箱用于此用途，绝不与他人分享。如有疑问，直接回复这封邮件即可。',
    disclaimer: 'Fairway Bourse是价格指南，不是经纪。与任何俱乐部均无关联。',
  },
  ja: {
    owner_signups: { subject: '{club}の追跡を開始しました', heading: '会員権の追跡を開始しました',
      intro: '{club}の会員権の参考価格が動いたら、メールでお知らせします。価格は毎週月曜日に確認しています。', cta: '{club}の今週の価格を見る' },
    sale_reports: { subject: '{club}の成約価格のご報告ありがとうございます', heading: '成約価格のご報告ありがとうございます',
      intro: 'すべての報告は、指数に反映する前にクラブの譲渡記録と照合します。成約価格として月のみ表示されます。お名前、メールアドレス、会員番号は公開されません。', cta: '{club}の価格を見る' },
    broker_claims: { subject: '仲介業者プロフィールの申請を受け付けました', heading: 'プロフィールの申請を受け付けました',
      intro: '2営業日以内に、確認のためメールでご連絡します。確認後は、お持ちいただいた売り出し情報にお名前が表示され、問い合わせが直接届きます。', cta: '仲介業者向けページを見る' },
    contact_messages: { subject: 'メッセージを受け付けました', heading: 'メッセージを受け付けました',
      intro: 'すべてのメッセージを担当者が読み、通常2営業日以内に返信します。送信内容の控えは以下のとおりです。', cta: '今週の価格に戻る' },
    details: 'ご入力内容',
    labels: { club: 'クラブ', membership: '会員権', price: '価格', sold_month: '成約月', includes_transfer_fee: '名義書換料込み',
      role: 'お立場', intent: '売却のご予定', firm: '会社名', clubs: '担当クラブ', topic: '件名', message: 'メッセージ' },
    footer: 'fairwaybourse.comのフォームをご利用いただいたため、このメールをお送りしています。メールアドレスはこの目的にのみ使用し、第三者に共有することはありません。ご質問はこのメールにそのままご返信ください。',
    disclaimer: 'Fairway Bourseは価格ガイドであり、仲介業者ではありません。いずれのクラブとも提携していません。',
  },
  ko: {
    owner_signups: { subject: '{club} 추적을 시작했습니다', heading: '회원권 추적을 시작했습니다',
      intro: '{club} 회원권의 참고 가격이 움직이면 이메일로 알려드립니다. 가격은 매주 월요일에 확인합니다.', cta: '{club} 이번 주 가격 보기' },
    sale_reports: { subject: '{club} 거래 가격을 알려주셔서 감사합니다', heading: '거래 가격을 알려주셔서 감사합니다',
      intro: '모든 신고는 지수에 반영하기 전에 클럽의 양도 기록과 대조합니다. 거래 가격으로 월만 표시됩니다. 이름, 이메일, 회원 번호는 공개되지 않습니다.', cta: '{club} 가격 보기' },
    broker_claims: { subject: '중개인 프로필 신청을 받았습니다', heading: '프로필 신청이 접수되었습니다',
      intro: '2영업일 이내에 확인을 위해 이메일을 드리겠습니다. 확인이 끝나면 가져오신 매물에 이름이 표시되고 문의가 직접 전달됩니다.', cta: '중개인 페이지 보기' },
    contact_messages: { subject: '메시지를 받았습니다', heading: '감사합니다. 메시지를 받았습니다',
      intro: '모든 메시지는 담당자가 직접 읽으며, 보통 2영업일 이내에 답장드립니다. 보내신 내용의 사본은 아래와 같습니다.', cta: '이번 주 가격으로 돌아가기' },
    details: '제출하신 내용',
    labels: { club: '클럽', membership: '회원권', price: '가격', sold_month: '거래 월', includes_transfer_fee: '명의개서료 포함',
      role: '거래 당사자', intent: '매도 계획', firm: '회사', clubs: '담당 클럽', topic: '주제', message: '메시지' },
    footer: 'fairwaybourse.com에서 양식을 제출하셔서 이 이메일을 보내드립니다. 이메일 주소는 이 용도로만 사용하며 다른 곳과 공유하지 않습니다. 궁금한 점이 있으면 이 이메일에 바로 답장해 주세요.',
    disclaimer: 'Fairway Bourse는 가격 안내 사이트이며 중개인이 아닙니다. 어떤 클럽과도 제휴하지 않습니다.',
  },
};

const esc = s => String(s).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
const fill = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => (v[k] !== undefined ? v[k] : ''));
const short = (v, n) => String(v === undefined || v === null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, n);

function monthName(ym, lang) {
  if (!/^\d{4}-\d{2}$/.test(ym || '')) return short(ym, 20);
  const loc = { en: 'en-SG', zh: 'zh-CN', ja: 'ja-JP', ko: 'ko-KR', ms: 'ms-MY', id: 'id-ID', th: 'th-TH-u-ca-gregory', vi: 'vi-VN', fil: 'fil-PH' }[lang] || 'en-SG';
  try { return new Date(ym + '-15T00:00:00Z').toLocaleDateString(loc, { year: 'numeric', month: 'long', timeZone: 'UTC' }); } catch { return ym; }
}

// What the email is about: the club, its page and a summary of what was sent.
function describe(form, row, meta, lang) {
  // Only fixed words from our own lookup reach the email. Anything a visitor typed is left out,
  // so nobody can use the form to mail their own text to someone else from our address.
  const L = (LOOKUP.labels && (LOOKUP.labels[lang] || LOOKUP.labels.en)) || {};
  const pick = (field, value) => (L[field] && typeof value === 'string' && Object.prototype.hasOwnProperty.call(L[field], value) ? L[field][value] : '');
  let clubId = short(row.club_id, 40);
  if (!Object.prototype.hasOwnProperty.call(LOOKUP.clubs, clubId)) clubId = '';
  const cls = typeof row.class_uid === 'string' && Object.prototype.hasOwnProperty.call(LOOKUP.classes, row.class_uid) ? row.class_uid : '';
  if (!clubId && cls) clubId = LOOKUP.classes[cls].club;
  const club = clubId ? LOOKUP.clubs[clubId] : null;
  const clubName = club ? club.name : '';
  const names = (LOOKUP.class_names && (LOOKUP.class_names[lang] || LOOKUP.class_names.en)) || {};
  const membership = cls ? names[cls] || LOOKUP.classes[cls].name : '';
  const rows = [];
  const add = (key, value) => { if (value) rows.push([key, value]); };
  if (form === 'owner_signups') {
    add('club', clubName); add('membership', membership); add('intent', pick('intent', row.intent));
  } else if (form === 'sale_reports') {
    const sym = club ? SYMBOL[club.country] || '' : '';
    const n = Number(row.price);
    add('club', clubName); add('membership', membership);
    add('price', Number.isFinite(n) && n >= 100 && n <= 1e10 ? sym + Math.round(n).toLocaleString('en-US') : '');
    add('sold_month', /^\d{4}-\d{2}$/.test(row.sold_month || '') ? monthName(row.sold_month, lang) : '');
    add('includes_transfer_fee', pick('includes_transfer_fee', row.includes_transfer_fee));
    add('role', pick('role', row.role));
  } else if (form === 'broker_claims') {
    const clubs = Array.isArray(row.clubs) ? row.clubs : row.clubs ? [row.clubs] : [];
    add('clubs', clubs.slice(0, 60).map(id => (typeof id === 'string' && Object.prototype.hasOwnProperty.call(LOOKUP.clubs, id) ? LOOKUP.clubs[id].short : '')).filter(Boolean).slice(0, 40).join(', '));
  } else if (form === 'contact_messages') {
    add('topic', pick('topic', row.topic));
  }
  const prefix = lang === 'en' ? '' : '/' + lang;
  const url = form === 'broker_claims' ? `${SITE}${prefix}/brokers/` : club && form !== 'contact_messages' ? `${SITE}${prefix}/clubs/${clubId}/` : `${SITE}${prefix}/`;
  return { clubName, clubShort: club ? club.short : clubName, rows, url };
}

function html(t, copy, info, lang) {
  const club = info.clubName || 'Fairway Bourse';
  const heading = fill(copy.heading, { club }), intro = fill(copy.intro, { club }), cta = fill(copy.cta, { club: info.clubShort || club });
  const summary = info.rows.map(([k, v], i) => `
              <tr>
                <td style="padding:12px 0;${i ? `border-top:1px solid ${C.rule};` : ''}font:13px/1.4 ${SANS};color:${C.muted};width:40%;vertical-align:top">${esc(t.labels[k] || k)}</td>
                <td style="padding:12px 0;${i ? `border-top:1px solid ${C.rule};` : ''}font:${k === 'price' ? `22px/1.2 ${SERIF}` : `15px/1.5 ${SANS}`};color:${C.ink};vertical-align:top;white-space:pre-wrap">${esc(v)}</td>
              </tr>`).join('');
  return `<!DOCTYPE html>
<html lang="${lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>${esc(heading)}</title>
<style>@media (max-width:480px){.px{padding-left:22px!important;padding-right:22px!important}.h1{font-size:26px!important}}</style>
</head>
<body style="margin:0;padding:0;background:${C.paper};-webkit-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">${esc(intro)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:${C.paper}">
  <tr><td align="center" style="padding:32px 12px">
    <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background:${C.card};border:1px solid ${C.rule}">
      <tr><td style="background:${C.bond};line-height:0"><a href="${SITE}${lang === 'en' ? '' : '/' + lang}/"><img src="${SITE}/static/email/header.png" width="600" alt="Fairway Bourse" style="display:block;width:100%;max-width:600px;height:auto;border:0;color:#F1F4F0;font:24px ${SERIF}"></a></td></tr>
      <tr><td class="px" style="padding:40px 40px 8px">
        <h1 class="h1" style="margin:0 0 16px;font:400 30px/1.2 ${SERIF};color:${C.ink};letter-spacing:-.005em">${esc(heading)}</h1>
        <p style="margin:0;font:16px/1.6 ${SANS};color:${C.ink}">${esc(intro)}</p>
      </td></tr>
      ${info.rows.length ? `<tr><td class="px" style="padding:24px 40px 8px">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:3px double ${C.frame}">
          <tr><td style="padding:18px 22px 6px">
            <p style="margin:0 0 4px;font:italic 15px/1.4 ${SERIF};color:${C.bond}">${esc(t.details)}</p>
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">${summary}
            </table>
          </td></tr>
        </table>
      </td></tr>` : ''}
      <tr><td class="px" style="padding:28px 40px 40px">
        <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
          <td style="background:${C.bond};border-radius:999px"><a href="${info.url}" style="display:inline-block;padding:14px 26px;font:600 15px/1 ${SANS};color:#FFFFFF;text-decoration:none;border-radius:999px">${esc(cta)}</a></td>
        </tr></table>
      </td></tr>
      <tr><td class="px" style="padding:22px 40px 30px;border-top:1px solid ${C.rule};background:#FAFAF8">
        <p style="margin:0 0 10px;font:13px/1.6 ${SANS};color:${C.muted}">${esc(t.footer)}</p>
        <p style="margin:0;font:12px/1.6 ${SANS};color:${C.faint}">${esc(t.disclaimer)} <a href="${SITE}/" style="color:${C.bond}">fairwaybourse.com</a></p>
      </td></tr>
    </table>
  </td></tr>
</table>
</body>
</html>`;
}

function text(t, copy, info) {
  const club = info.clubName || 'Fairway Bourse';
  const lines = [fill(copy.heading, { club }), '', fill(copy.intro, { club }), ''];
  if (info.rows.length) {
    lines.push(t.details + ':');
    for (const [k, v] of info.rows) lines.push(`${t.labels[k] || k}: ${v}`);
    lines.push('');
  }
  lines.push(`${fill(copy.cta, { club: info.clubShort || club })}: ${info.url}`, '', t.footer, t.disclaimer);
  return lines.join('\n');
}

// Returns {subject, html, text} for a form, or null if there's nothing to send.
function confirmation(form, row, meta) {
  const raw = String((meta && meta.lang) || row.lang || 'en').toLowerCase().replace(/[-_].*/, '');
  const lang = COPY[raw] ? raw : 'en';
  const t = COPY[lang], copy = t[form];
  if (!copy) return null;
  const info = describe(form, row, meta || {}, lang);
  const club = info.clubName || 'Fairway Bourse';
  return { subject: fill(copy.subject, { club }).slice(0, 150), html: html(t, copy, info, lang), text: text(t, copy, info) };
}

module.exports = { confirmation };
