-- Local development only. Run after migrations with psql -X -v ON_ERROR_STOP=1 -d kotoba_dev -f seed.sql
BEGIN;

DO $$
BEGIN
    IF CURRENT_DATABASE() !~ '(_dev|_test)$'
       OR (INET_SERVER_ADDR() IS NOT NULL AND INET_SERVER_ADDR() NOT IN ('127.0.0.1', '::1')) THEN
        RAISE EXCEPTION 'Use a local database ending in _dev or _test';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM alembic_version WHERE version_num = '004') THEN
        RAISE EXCEPTION 'Run migrations before seeding';
    END IF;
END $$;

SELECT PG_ADVISORY_XACT_LOCK(40042);

CREATE TEMP TABLE seed_words (
    id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),
    deck TEXT NOT NULL,
    word TEXT NOT NULL,
    reading TEXT NOT NULL,
    meaning TEXT NOT NULL,
    japanese TEXT NOT NULL,
    english TEXT NOT NULL,
    UNIQUE (word, reading)
) ON COMMIT DROP;

-- Hiragana readings, including homographs, small kana and long vowels.
INSERT INTO seed_words (deck, word, reading, meaning, japanese, english) VALUES
    ('Travel', '旅行', 'りょこう', 'travel', '家族で旅行する。', 'We travel as a family.'),
    ('Travel', '駅', 'えき', 'station', '駅で会おう。', 'Meet me at the station.'),
    ('Travel', '電車', 'でんしゃ', 'train', '電車が来た。', 'The train arrived.'),
    ('Travel', '新幹線', 'しんかんせん', 'bullet train', '新幹線で京都へ行く。', 'I take the bullet train to Kyoto.'),
    ('Travel', '空港', 'くうこう', 'airport', '空港まで遠い。', 'The airport is far away.'),
    ('Travel', '飛行機', 'ひこうき', 'airplane', '飛行機に乗る。', 'I board the plane.'),
    ('Travel', '切符', 'きっぷ', 'ticket', '切符を二枚ください。', 'Two tickets, please.'),
    ('Travel', '改札', 'かいさつ', 'ticket gate', '改札の前で待つ。', 'I wait in front of the ticket gate.'),
    ('Travel', '乗換', 'のりかえ', 'transfer', '乗換は一回です。', 'There is one transfer.'),
    ('Travel', '地下鉄', 'ちかてつ', 'subway', '地下鉄が便利だ。', 'The subway is convenient.'),
    ('Travel', '出発', 'しゅっぱつ', 'departure', '出発は朝六時です。', 'Departure is at six in the morning.'),
    ('Travel', '到着', 'とうちゃく', 'arrival', '到着が遅れた。', 'The arrival was delayed.'),
    ('Travel', '予約', 'よやく', 'reservation', '予約を変更する。', 'I change my reservation.'),
    ('Travel', '旅館', 'りょかん', 'Japanese inn', '温泉旅館に泊まる。', 'I stay at a hot spring inn.'),
    ('Travel', '荷物', 'にもつ', 'luggage', '荷物を預ける。', 'I check my luggage.'),
    ('Travel', '地図', 'ちず', 'map', '地図を開く。', 'I open the map.'),
    ('Travel', '道', 'みち', 'road', 'この道を進む。', 'I follow this road.'),
    ('Travel', '交差点', 'こうさてん', 'intersection', '交差点を右に曲がる。', 'Turn right at the intersection.'),
    ('Travel', '運賃', 'うんちん', 'fare', '運賃はいくらですか。', 'How much is the fare?'),
    ('Travel', '片道', 'かたみち', 'one way', '片道で一時間かかる。', 'It takes an hour each way.'),
    ('Food', '朝食', 'ちょうしょく', 'breakfast', '朝食を作る。', 'I make breakfast.'),
    ('Food', '昼食', 'ちゅうしょく', 'lunch', '昼食は何ですか。', 'What is for lunch?'),
    ('Food', '夕食', 'ゆうしょく', 'dinner', '夕食に魚を焼く。', 'I grill fish for dinner.'),
    ('Food', '料理', 'りょうり', 'cooking', '料理が好きです。', 'I like cooking.'),
    ('Food', '野菜', 'やさい', 'vegetable', '野菜を洗う。', 'I wash the vegetables.'),
    ('Food', '果物', 'くだもの', 'fruit', '果物を切る。', 'I cut the fruit.'),
    ('Food', '卵', 'たまご', 'egg', '卵を割る。', 'I crack an egg.'),
    ('Food', '牛乳', 'ぎゅうにゅう', 'milk', '牛乳を飲む。', 'I drink milk.'),
    ('Food', '砂糖', 'さとう', 'sugar', '砂糖を少し入れる。', 'I add a little sugar.'),
    ('Food', '塩', 'しお', 'salt', '塩を取ってください。', 'Please pass the salt.'),
    ('Food', '醤油', 'しょうゆ', 'soy sauce', '醤油をかける。', 'I pour soy sauce over it.'),
    ('Food', '味噌汁', 'みそしる', 'miso soup', '味噌汁が熱い。', 'The miso soup is hot.'),
    ('Food', '弁当', 'べんとう', 'packed lunch', '弁当を持っていく。', 'I take a packed lunch.'),
    ('Food', '食堂', 'しょくどう', 'cafeteria', '食堂で食べる。', 'I eat in the cafeteria.'),
    ('Food', '注文', 'ちゅうもん', 'order', '注文をお願いします。', 'I would like to order.'),
    ('Food', '箸', 'はし', 'chopsticks', '箸を使う。', 'I use chopsticks.'),
    ('Food', '皿', 'さら', 'plate', '皿を並べる。', 'I set out the plates.'),
    ('Food', '肉', 'にく', 'meat', '肉を焼く。', 'I grill the meat.'),
    ('Food', '魚', 'さかな', 'fish', '魚を選ぶ。', 'I choose a fish.'),
    ('Food', 'お茶', 'おちゃ', 'tea', 'お茶を入れる。', 'I make tea.'),
    ('Study', '学校', 'がっこう', 'school', '学校へ歩いて行く。', 'I walk to school.'),
    ('Study', '教室', 'きょうしつ', 'classroom', '教室は二階です。', 'The classroom is upstairs.'),
    ('Study', '先生', 'せんせい', 'teacher', '先生に聞く。', 'I ask the teacher.'),
    ('Study', '学生', 'がくせい', 'student', '弟は学生です。', 'My younger brother is a student.'),
    ('Study', '大学', 'だいがく', 'university', '大学で歴史を学ぶ。', 'I study history at university.'),
    ('Study', '授業', 'じゅぎょう', 'class', '授業が始まる。', 'Class begins.'),
    ('Study', '宿題', 'しゅくだい', 'homework', '宿題を終えた。', 'I finished my homework.'),
    ('Study', '試験', 'しけん', 'exam', '試験に合格した。', 'I passed the exam.'),
    ('Study', '勉強', 'べんきょう', 'study', '毎日勉強する。', 'I study every day.'),
    ('Study', '練習', 'れんしゅう', 'practice', '発音を練習する。', 'I practice pronunciation.'),
    ('Study', '復習', 'ふくしゅう', 'review', '今日の授業を復習する。', 'I review today''s lesson.'),
    ('Study', '予習', 'よしゅう', 'preparation for class', '明日の予習をする。', 'I prepare for tomorrow''s class.'),
    ('Study', '辞書', 'じしょ', 'dictionary', '辞書で調べる。', 'I look it up in a dictionary.'),
    ('Study', '漢字', 'かんじ', 'kanji', '漢字を五つ覚える。', 'I learn five kanji.'),
    ('Study', '日本語', 'にほんご', 'Japanese language', '日本語を話す。', 'I speak Japanese.'),
    ('Study', '文法', 'ぶんぽう', 'grammar', '文法を学ぶ。', 'I study grammar.'),
    ('Study', '質問', 'しつもん', 'question', '質問があります。', 'I have a question.'),
    ('Study', '答え', 'こたえ', 'answer', '答えを書く。', 'I write the answer.'),
    ('Study', '図書館', 'としょかん', 'library', '図書館で本を借りる。', 'I borrow a book from the library.'),
    ('Study', '鉛筆', 'えんぴつ', 'pencil', '鉛筆を削る。', 'I sharpen a pencil.'),
    ('Work', '会社', 'かいしゃ', 'company', '会社に着いた。', 'I arrived at the office.'),
    ('Work', '仕事', 'しごと', 'work', '仕事が終わった。', 'I finished work.'),
    ('Work', '会議', 'かいぎ', 'meeting', '会議に出る。', 'I attend a meeting.'),
    ('Work', '資料', 'しりょう', 'materials', '資料を印刷する。', 'I print the materials.'),
    ('Work', '連絡', 'れんらく', 'contact', '後で連絡します。', 'I will contact you later.'),
    ('Work', '確認', 'かくにん', 'confirmation', '内容を確認する。', 'I check the contents.'),
    ('Work', '報告', 'ほうこく', 'report', '結果を報告する。', 'I report the results.'),
    ('Work', '相談', 'そうだん', 'consultation', '上司に相談する。', 'I consult my manager.'),
    ('Work', '予定', 'よてい', 'plan', '予定を立てる。', 'I make plans.'),
    ('Work', '締め切り', 'しめきり', 'deadline', '締め切りは金曜日だ。', 'The deadline is Friday.'),
    ('Work', '出張', 'しゅっちょう', 'business trip', '大阪へ出張する。', 'I go to Osaka on business.'),
    ('Work', '残業', 'ざんぎょう', 'overtime', '今日は残業しない。', 'I will not work overtime today.'),
    ('Work', '給料', 'きゅうりょう', 'salary', '給料が上がった。', 'My salary went up.'),
    ('Work', '休暇', 'きゅうか', 'vacation', '休暇を取る。', 'I take a vacation.'),
    ('Work', '同僚', 'どうりょう', 'colleague', '同僚と話す。', 'I talk with a colleague.'),
    ('Work', '部長', 'ぶちょう', 'department manager', '部長に会う。', 'I meet the department manager.'),
    ('Work', '面接', 'めんせつ', 'interview', '面接を受ける。', 'I have an interview.'),
    ('Work', '経験', 'けいけん', 'experience', '経験を積む。', 'I gain experience.'),
    ('Work', '契約', 'けいやく', 'contract', '契約を結ぶ。', 'I sign a contract.'),
    ('Work', '責任', 'せきにん', 'responsibility', '責任を持って働く。', 'I work responsibly.'),
    ('Nature', '山', 'やま', 'mountain', '山に登る。', 'I climb a mountain.'),
    ('Nature', '川', 'かわ', 'river', '川で泳ぐ。', 'I swim in the river.'),
    ('Nature', '海', 'うみ', 'sea', '海が見える。', 'I can see the sea.'),
    ('Nature', '空', 'そら', 'sky', '空が青い。', 'The sky is blue.'),
    ('Nature', '空', 'から', 'empty', '箱は空だ。', 'The box is empty.'),
    ('Nature', '森', 'もり', 'forest', '森を歩く。', 'I walk through the forest.'),
    ('Nature', '湖', 'みずうみ', 'lake', '湖の近くに住む。', 'I live near a lake.'),
    ('Nature', '花', 'はな', 'flower', '花が咲く。', 'Flowers bloom.'),
    ('Nature', '桜', 'さくら', 'cherry blossom', '桜が満開だ。', 'The cherry blossoms are in full bloom.'),
    ('Nature', '紅葉', 'こうよう', 'autumn colors', '紅葉を見に行く。', 'I go to see the autumn colors.'),
    ('Nature', '紅葉', 'もみじ', 'Japanese maple', '庭に紅葉を植えた。', 'I planted a Japanese maple in the garden.'),
    ('Nature', '風', 'かぜ', 'wind', '風が強い。', 'The wind is strong.'),
    ('Nature', '雪', 'ゆき', 'snow', '雪が積もった。', 'Snow has piled up.'),
    ('Nature', '雨', 'あめ', 'rain', '雨が降っている。', 'It is raining.'),
    ('Nature', '天気', 'てんき', 'weather', '天気がいい。', 'The weather is nice.'),
    ('Nature', '気温', 'きおん', 'air temperature', '気温が下がった。', 'The temperature dropped.'),
    ('Nature', '台風', 'たいふう', 'typhoon', '台風が近づく。', 'A typhoon approaches.'),
    ('Nature', '地震', 'じしん', 'earthquake', '地震で目が覚めた。', 'An earthquake woke me up.'),
    ('Nature', '太陽', 'たいよう', 'sun', '太陽が昇る。', 'The sun rises.'),
    ('Nature', '星', 'ほし', 'star', '星を数える。', 'I count the stars.'),
    ('Home', '家', 'いえ', 'house', '家を建てる。', 'We build a house.'),
    ('Home', '部屋', 'へや', 'room', '部屋を片付ける。', 'I tidy my room.'),
    ('Home', '玄関', 'げんかん', 'entrance hall', '玄関で靴を脱ぐ。', 'I take off my shoes at the entrance.'),
    ('Home', '台所', 'だいどころ', 'kitchen', '台所に立つ。', 'I stand in the kitchen.'),
    ('Home', '窓', 'まど', 'window', '窓を開ける。', 'I open the window.'),
    ('Home', '鍵', 'かぎ', 'key', '鍵をなくした。', 'I lost my key.'),
    ('Home', '机', 'つくえ', 'desk', '机の上に置く。', 'I put it on the desk.'),
    ('Home', '椅子', 'いす', 'chair', '椅子に座る。', 'I sit on a chair.'),
    ('Home', '時計', 'とけい', 'clock', '時計を見る。', 'I look at the clock.'),
    ('Home', '冷蔵庫', 'れいぞうこ', 'refrigerator', '冷蔵庫に入れる。', 'I put it in the fridge.'),
    ('Home', '洗濯機', 'せんたくき', 'washing machine', '洗濯機を使う。', 'I use the washing machine.'),
    ('Home', '掃除', 'そうじ', 'cleaning', '朝に掃除する。', 'I clean in the morning.'),
    ('Home', '洗濯', 'せんたく', 'laundry', '洗濯をする。', 'I do the laundry.'),
    ('Home', '布団', 'ふとん', 'futon', '布団を敷く。', 'I lay out the futon.'),
    ('Home', '電気', 'でんき', 'electricity', '電気を節約する。', 'We save electricity.'),
    ('Home', '風呂', 'ふろ', 'bath', '風呂に入る。', 'I take a bath.'),
    ('Home', '庭', 'にわ', 'garden', '庭で遊ぶ。', 'We play in the garden.'),
    ('Home', '階段', 'かいだん', 'stairs', '階段を上る。', 'I go up the stairs.'),
    ('Home', '屋根', 'やね', 'roof', '屋根を直す。', 'I fix the roof.'),
    ('Home', '家賃', 'やちん', 'rent', '家賃を払う。', 'I pay the rent.'),
    ('Time', '今日', 'きょう', 'today', '今日は休みです。', 'Today is a day off.'),
    ('Time', '昨日', 'きのう', 'yesterday', '昨日は暑かった。', 'It was hot yesterday.'),
    ('Time', '明日', 'あした', 'tomorrow', '明日また来ます。', 'I will come again tomorrow.'),
    ('Time', '明日', 'あす', 'tomorrow (formal)', '明日の予定を発表します。', 'I will announce tomorrow''s schedule.'),
    ('Time', '一昨日', 'おととい', 'the day before yesterday', '一昨日帰った。', 'I came back the day before yesterday.'),
    ('Time', '明後日', 'あさって', 'the day after tomorrow', '明後日会おう。', 'Let''s meet the day after tomorrow.'),
    ('Time', '毎朝', 'まいあさ', 'every morning', '毎朝走る。', 'I run every morning.'),
    ('Time', '毎晩', 'まいばん', 'every evening', '毎晩本を読む。', 'I read every evening.'),
    ('Time', '今週', 'こんしゅう', 'this week', '今週は忙しい。', 'I am busy this week.'),
    ('Time', '来週', 'らいしゅう', 'next week', '来週遊びに来て。', 'Come visit next week.'),
    ('Time', '先週', 'せんしゅう', 'last week', '先週引っ越した。', 'I moved last week.'),
    ('Time', '来月', 'らいげつ', 'next month', '来月結婚する。', 'I am getting married next month.'),
    ('Time', '去年', 'きょねん', 'last year', '去年日本に来た。', 'I came to Japan last year.'),
    ('Time', '今年', 'ことし', 'this year', '今年は雪が多い。', 'There is a lot of snow this year.'),
    ('Time', '来年', 'らいねん', 'next year', '来年卒業する。', 'I graduate next year.'),
    ('Time', '時間', 'じかん', 'time', '時間が足りない。', 'There is not enough time.'),
    ('Time', '午前', 'ごぜん', 'morning', '午前九時に始まる。', 'It starts at nine in the morning.'),
    ('Time', '午後', 'ごご', 'afternoon', '午後は暇です。', 'I am free this afternoon.'),
    ('Time', '一日', 'ついたち', 'first day of the month', '四月一日に始まる。', 'It starts on April first.'),
    ('Time', '一日', 'いちにち', 'one day', '一日で終わった。', 'I finished it in one day.'),
    ('Health', '病院', 'びょういん', 'hospital', '病院に行く。', 'I go to the hospital.'),
    ('Health', '医者', 'いしゃ', 'doctor', '医者に診てもらう。', 'I see a doctor.'),
    ('Health', '看護師', 'かんごし', 'nurse', '看護師を呼ぶ。', 'I call a nurse.'),
    ('Health', '薬', 'くすり', 'medicine', '薬を飲む。', 'I take medicine.'),
    ('Health', '薬局', 'やっきょく', 'pharmacy', '薬局で買う。', 'I buy it at the pharmacy.'),
    ('Health', '健康', 'けんこう', 'health', '健康を守る。', 'I protect my health.'),
    ('Health', '病気', 'びょうき', 'illness', '病気が治った。', 'I recovered from my illness.'),
    ('Health', '風邪', 'かぜ', 'cold', '風邪を引いた。', 'I caught a cold.'),
    ('Health', '熱', 'ねつ', 'fever', '熱があります。', 'I have a fever.'),
    ('Health', '頭痛', 'ずつう', 'headache', '頭痛がする。', 'I have a headache.'),
    ('Health', '体', 'からだ', 'body', '体を動かす。', 'I move my body.'),
    ('Health', '顔', 'かお', 'face', '顔を洗う。', 'I wash my face.'),
    ('Health', '目', 'め', 'eye', '目を閉じる。', 'I close my eyes.'),
    ('Health', '耳', 'みみ', 'ear', '耳が痛い。', 'My ear hurts.'),
    ('Health', '歯', 'は', 'tooth', '歯を磨く。', 'I brush my teeth.'),
    ('Health', '手', 'て', 'hand', '手を洗う。', 'I wash my hands.'),
    ('Health', '足', 'あし', 'foot', '足が冷たい。', 'My feet are cold.'),
    ('Health', '運動', 'うんどう', 'exercise', '毎日運動する。', 'I exercise every day.'),
    ('Health', '睡眠', 'すいみん', 'sleep', '十分な睡眠を取る。', 'I get enough sleep.'),
    ('Health', '休憩', 'きゅうけい', 'break', '少し休憩しよう。', 'Let''s take a short break.'),
    ('Shopping', '店', 'みせ', 'shop', '店を開く。', 'I open a shop.'),
    ('Shopping', '買い物', 'かいもの', 'shopping', '買い物に行く。', 'I go shopping.'),
    ('Shopping', '商品', 'しょうひん', 'product', '商品を選ぶ。', 'I choose a product.'),
    ('Shopping', '値段', 'ねだん', 'price', '値段を聞く。', 'I ask the price.'),
    ('Shopping', '料金', 'りょうきん', 'charge', '料金を払う。', 'I pay the fee.'),
    ('Shopping', '財布', 'さいふ', 'wallet', '財布を忘れた。', 'I forgot my wallet.'),
    ('Shopping', '現金', 'げんきん', 'cash', '現金で払う。', 'I pay in cash.'),
    ('Shopping', '小銭', 'こぜに', 'small change', '小銭がありますか。', 'Do you have any change?'),
    ('Shopping', '割引', 'わりびき', 'discount', '学生割引がある。', 'There is a student discount.'),
    ('Shopping', '半額', 'はんがく', 'half price', '今日は半額だ。', 'It is half price today.'),
    ('Shopping', '無料', 'むりょう', 'free of charge', '入場は無料です。', 'Admission is free.'),
    ('Shopping', '袋', 'ふくろ', 'bag', '袋は要りません。', 'I do not need a bag.'),
    ('Shopping', '領収書', 'りょうしゅうしょ', 'receipt', '領収書をください。', 'Please give me a receipt.'),
    ('Shopping', '店員', 'てんいん', 'shop assistant', '店員に聞く。', 'I ask a shop assistant.'),
    ('Shopping', '売り場', 'うりば', 'sales floor', '靴の売り場はどこですか。', 'Where is the shoe department?'),
    ('Shopping', '返品', 'へんぴん', 'return of goods', 'この服を返品したい。', 'I want to return these clothes.'),
    ('Shopping', '交換', 'こうかん', 'exchange', '別の色と交換する。', 'I exchange it for another color.'),
    ('Shopping', '人気', 'にんき', 'popularity', 'この店は人気がある。', 'This shop is popular.'),
    ('Shopping', '人気', 'ひとけ', 'sign of people', '夜は人気がない。', 'At night there is no one around.'),
    ('Shopping', '品切れ', 'しなぎれ', 'out of stock', 'ただいま品切れです。', 'It is currently out of stock.'),
    ('Actions', '上げる', 'あげる', 'to raise', '手を上げる。', 'I raise my hand.'),
    ('Actions', '下げる', 'さげる', 'to lower', '頭を下げる。', 'I lower my head.'),
    ('Actions', '取る', 'とる', 'to take', '本を手に取る。', 'I pick up a book.'),
    ('Actions', '出す', 'だす', 'to take out', '財布を出す。', 'I take out my wallet.'),
    ('Actions', '引く', 'ひく', 'to pull', 'ドアを引く。', 'I pull the door.'),
    ('Actions', '開く', 'ひらく', 'to open', '本を開く。', 'I open a book.'),
    ('Actions', '開く', 'あく', 'to open by itself', 'ドアが開く。', 'The door opens.'),
    ('Actions', '食べる', 'たべる', 'to eat', '朝ご飯を食べる。', 'I eat breakfast.'),
    ('Actions', '飲む', 'のむ', 'to drink', '水を飲む。', 'I drink water.'),
    ('Actions', '書く', 'かく', 'to write', '名前を書く。', 'I write my name.'),
    ('Actions', '読む', 'よむ', 'to read', '新聞を読む。', 'I read the newspaper.'),
    ('Actions', '聞く', 'きく', 'to listen', '音楽を聞く。', 'I listen to music.'),
    ('Actions', '見る', 'みる', 'to see', '星を見る。', 'I look at the stars.'),
    ('Actions', '話す', 'はなす', 'to speak', 'ゆっくり話す。', 'I speak slowly.'),
    ('Actions', '歩く', 'あるく', 'to walk', '公園を歩く。', 'I walk in the park.'),
    ('Actions', '走る', 'はしる', 'to run', '駅まで走る。', 'I run to the station.'),
    ('Actions', '帰る', 'かえる', 'to return home', '六時に帰る。', 'I go home at six.'),
    ('Actions', '買う', 'かう', 'to buy', '花を買う。', 'I buy flowers.'),
    ('Actions', '売る', 'うる', 'to sell', '古い本を売る。', 'I sell my old books.'),
    ('Actions', '作る', 'つくる', 'to make', '夕飯を作る。', 'I make dinner.');

-- Stable fixture IDs keep manually edited words intact on subsequent runs.
UPDATE seed_words SET id = MD5('kotoba.dev/' || word || '/' || reading)::UUID;
DELETE FROM seed_words s WHERE EXISTS (
    SELECT 1 FROM words w WHERE w.id = s.id
        OR (w.normalized_word = s.word AND w.normalized_reading = s.reading)
);

INSERT INTO decks (name, description)
SELECT DISTINCT 'Practice · ' || deck, 'Local practice vocabulary'
FROM seed_words ON CONFLICT (name) DO NOTHING;

INSERT INTO words (id, word, reading, normalized_word, normalized_reading, part_of_speech)
SELECT id, word, reading, word, reading, CASE WHEN deck = 'Actions' THEN 'Verb' END
FROM seed_words;

INSERT INTO memberships (word_id, deck_id)
SELECT s.id, d.id FROM seed_words s JOIN decks d ON d.name = 'Practice · ' || s.deck;

INSERT INTO meanings (word_id, definition, display_order)
SELECT id, meaning, 0 FROM seed_words;

INSERT INTO examples (word_id, japanese, english, reading)
SELECT id, japanese, english, '' FROM seed_words;

INSERT INTO tags (name)
SELECT DISTINCT deck FROM seed_words ON CONFLICT DO NOTHING;

INSERT INTO word_tags (word_id, tag_id)
SELECT s.id, t.id FROM seed_words s JOIN tags t ON t.name = s.deck;

INSERT INTO sources (title)
SELECT 'Local practice' WHERE EXISTS (SELECT 1 FROM seed_words) ON CONFLICT DO NOTHING;

INSERT INTO word_sources (word_id, source_id)
SELECT s.id, src.id FROM seed_words s JOIN sources src ON src.title = 'Local practice';

WITH created AS (
    INSERT INTO cards (word_id, kind)
    SELECT s.id, k.kind FROM seed_words s
    CROSS JOIN (VALUES ('Recognition'), ('Reading'), ('Production')) AS k(kind)
    RETURNING id
)
INSERT INTO states (card_id) SELECT id FROM created;

-- Five baseline words also have a second, reversible source of meanings and examples.
CREATE TEMP TABLE seed_extra ON COMMIT DROP AS
SELECT s.id, x.meaning, x.japanese, x.english,
       JSONB_BUILD_OBJECT(
           'word', s.word, 'reading', s.reading, 'meanings', JSONB_BUILD_ARRAY(s.meaning),
           'examples', JSONB_BUILD_ARRAY(JSONB_BUILD_OBJECT(
               'japanese', s.japanese, 'english', s.english, 'reading', '')),
           'tags', JSONB_BUILD_ARRAY(s.deck), 'sources', JSONB_BUILD_ARRAY('Local practice'),
           'decks', JSONB_BUILD_ARRAY('Practice · Actions', 'Practice · Word history'),
           'notes', NULL, 'part_of_speech', 'Verb', 'jlpt_level', NULL
       ) AS prior,
       JSONB_BUILD_OBJECT('japanese', x.japanese, 'english', x.english, 'reading', '') AS example
FROM seed_words s JOIN (VALUES
    ('上げる', 'to increase', '値段を上げる。', 'I increase the price.'),
    ('下げる', 'to turn down', '音量を下げる。', 'I turn down the volume.'),
    ('取る', 'to obtain', '資格を取る。', 'I obtain a qualification.'),
    ('出す', 'to submit', '宿題を出す。', 'I submit my homework.'),
    ('引く', 'to subtract', '十から三を引く。', 'I subtract three from ten.')
) AS x(word, meaning, japanese, english) USING (word);

INSERT INTO decks (name, description, color)
SELECT 'Practice · Word history', 'Reveal an answer and open History to try reverting a contribution.', '#7862bc'
WHERE EXISTS (SELECT 1 FROM seed_extra) ON CONFLICT DO NOTHING;

INSERT INTO memberships (word_id, deck_id)
SELECT x.id, d.id FROM seed_extra x JOIN decks d ON d.name = 'Practice · Word history';

INSERT INTO meanings (word_id, definition, display_order)
SELECT id, meaning, 1 FROM seed_extra;

INSERT INTO examples (word_id, japanese, english, reading, created_at)
SELECT id, japanese, english, '', CLOCK_TIMESTAMP() FROM seed_extra;

WITH batch AS (
    INSERT INTO import_batches (source, filename, mode, actor, summary)
    SELECT 'JSON', 'additional-meanings.json', 'merge', 'Demo learner',
           JSONB_BUILD_OBJECT('received', COUNT(*), 'updated', COUNT(*), 'saved', COUNT(*),
               'inserted', 0, 'linked_to_deck', 0, 'skipped', 0, 'failed', 0, 'ambiguous_rows', '[]'::JSONB)
    FROM seed_extra HAVING COUNT(*) > 0
    RETURNING id
), revisions AS (
    INSERT INTO word_revisions (word_id, batch_id, origin, actor, row_number, prior, result)
    SELECT x.id, b.id, 'JSON', 'Demo learner', ROW_NUMBER() OVER (ORDER BY x.id), x.prior,
           x.prior || JSONB_BUILD_OBJECT(
               'meanings', (x.prior->'meanings') || JSONB_BUILD_ARRAY(x.meaning),
               'examples', (x.prior->'examples') || JSONB_BUILD_ARRAY(x.example))
    FROM seed_extra x CROSS JOIN batch b
    RETURNING id, word_id
)
INSERT INTO word_contributions (revision_id, position, change)
SELECT r.id, c.position, JSONB_BUILD_OBJECT('action', 'add', 'field', c.field, 'value', c.value)
FROM revisions r JOIN seed_extra x ON x.id = r.word_id
CROSS JOIN LATERAL (VALUES (1, 'meanings', TO_JSONB(x.meaning)), (2, 'examples', x.example))
    AS c(position, field, value);

SELECT COUNT(*) AS words_added, COUNT(*) * 3 AS cards_added FROM seed_words;
COMMIT;
