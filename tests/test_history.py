import os
import json
import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from history import main,markdown_index,matrix,CATEGORIES
from test_contracts import create_symlink
ROOT=Path(__file__).resolve().parents[1]
class HistoryTests(unittest.TestCase):
    def test_matrix_has_each_year_category_once(self):
        data=matrix();end=int(data['cutoff'][:4]); keys=[(r['year'],r['category']) for r in data['cells']]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(set(keys),{(y,c) for y in range(2009,end+1) for c in CATEGORIES})
    def test_unknown_year_is_not_assigned_to_each_era_year(self):
        data=matrix()
        for cell in data['cells']:
            self.assertNotIn('early-233',cell['date_supported_entry_ids'])
    def test_candidates_are_prioritized(self):
        data=matrix();priorities=[x['priority'] for x in data['research_queue']]
        self.assertEqual(priorities,sorted(priorities))
    def test_maintained_markdown_uses_current_matrix_counts(self):
        data=matrix();text=markdown_index()
        self.assertIn(f"当前队列{len(data['research_queue'])}条",text)
        self.assertIn(f"输出为{len(data['cells'])}个年份×分类格",text)
        self.assertEqual(text,(ROOT/'references'/'history-index.md').read_text(encoding='utf-8'))
    def test_markdown_queue_lists_every_entry_in_priority_order(self):
        queue=matrix()['research_queue']
        section=markdown_index().split('## 研究队列\n',1)[1]
        ids=[line.split(' | `',1)[1].split('`',1)[0]
             for line in section.splitlines()
             if line.startswith('| ') and ' | `' in line]
        self.assertEqual(ids,[item['entry_id'] for item in queue])
        self.assertEqual(len(ids),len(set(ids)))
        self.assertIn('recent-real-person', {item['entry_id'] for item in queue})
        self.assertIn('2026年已收录的传播事件',markdown_index())

    def test_2026_navigation_covers_existing_autumn_batch(self):
        from atlas import load_catalogue
        entries,_,_=load_catalogue(ROOT)
        page=(ROOT/'references'/'history-map.md').read_text(encoding='utf-8')
        section=page.split('## 2026年夏末至秋季的已收录传播\n',1)[1].split('\n## ',1)[0]
        entry_ids=('recent-26-shanshenbu','recent-26-gouxiong','recent-26-world-tour',
                   'recent-26-zhuanben','recent-26-suanle','recent-26-feidudu',
                   'recent-26-bushaoxin','recent-26-hongguoti','recent-26-boji',
                   'recent-26-dashui','recent-26-huangmao','recent-26-bluefish',
                   'recent-26-yuzai','recent-26-delta-call')
        by_id={entry['id']:entry for entry in entries}
        for entry_id in entry_ids:
            with self.subTest(entry_id=entry_id):
                self.assertIn(by_id[entry_id]['term'],section)

    def test_output_must_be_new_and_outside_project(self):
        inside=ROOT/'history-output.json'
        inside.unlink(missing_ok=True)
        self.assertEqual(main(['--output',str(inside)]),2)
        self.assertFalse(inside.exists())
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);output=base/'history.json'
            self.assertEqual(main(['--output',str(output)]),0)
            self.assertEqual(__import__('json').loads(output.read_text(encoding='utf-8'))['format'],
                             'bilibili-meme-atlas-history-matrix/v2')
            self.assertEqual(main(['--output',str(output)]),2)
    def test_output_parent_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);real=base/'real';real.mkdir();linked=base/'linked'
            create_symlink(self, linked, real, target_is_directory=True)
            output=linked/'history.json'
            self.assertEqual(main(['--output',str(output)]),2)
            self.assertFalse((real/'history.json').exists())


class HistoricalEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_related_family_terms_are_not_exact_aliases(self):
        from atlas import get_entries, search
        entry = self.by_id['early-german-orthopedics']
        self.assertNotIn('伪骨科', entry['aliases'])
        self.assertIn('伪骨科', entry['tags'])
        self.assertEqual(get_entries(self.entries, '伪骨科'), [])
        result = search(self.entries, '伪骨科')
        self.assertIn(entry['id'], [row['entry']['id'] for row in result['results']])

    def test_lancer_attribute_is_not_universalized(self):
        entry = self.by_id['early-lancer-luck']
        self.assertIn('库丘林', entry['meaning'])
        self.assertIn('迪卢木多', entry['meaning'])
        self.assertIn('并非所有Lancer', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['early-src-lancer-mooncell']['claims'])
        self.assertEqual(refs['early-src-lancer-bili-quiz']['claims'], ['platform_usage'])

    def test_kuroko_uploader_is_not_promoted_to_original_creator(self):
        from atlas import search
        entry = self.by_id['early-kuroko']
        self.assertEqual(entry['origin']['bilibili_role'], 'imported')
        self.assertIn('sm13060333', entry['origin']['summary'])
        self.assertIn('上传者', entry['origin']['summary'])
        self.assertEqual(entry['evidence_status'], 'partial')
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertEqual(self.sources['early-src-kuroko-materials']['access_level'], 'full')
        self.assertIn('meaning', refs['early-src-kuroko-materials']['claims'])
        self.assertNotIn('origin', refs['early-src-kuroko-materials']['claims'])
        result = search(self.entries, entry['term'])
        self.assertIn(entry['id'], [row['entry']['id'] for row in result['results']])

    def test_senbonzakura_author_date_is_separate_from_arrangement(self):
        entry = self.by_id['early-senbonzakura']
        self.assertEqual(entry['origin']['date'], '2011-09-17')
        self.assertEqual(entry['origin']['precision'], 'exact')
        original = self.sources['early-src-senbonzakura-official']
        self.assertEqual((original['source_type'], original['access_level']), ('primary', 'full'))
        self.assertIn('2011年9月17日', original['supports'])
        arrangement = self.sources['early-src-guzheng']
        self.assertEqual(arrangement['access_level'], 'full')
        self.assertIn('2014年7月', arrangement['supports'])

    def test_song_and_pv_keep_separate_dates(self):
        entry = self.by_id['early-millennium-food-song']
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('2012年6月29日、7月13日分别投稿', entry['origin']['summary'])
        self.assertNotEqual(entry['id'], self.by_id['early-food-princess']['id'])
        self.assertEqual(self.sources['early-src-luotianyi-character']['access_level'], 'full')
        self.assertIn('未列原曲和PV的具体投稿日期',
                      self.sources['early-src-luotianyi-character']['limitations'])

    def test_music_distribution_nodes_are_not_collapsed(self):
        self.assertIn('2010年1月27日', self.sources['early-src-renai-disc']['supports'])
        self.assertIn('2011年', self.sources['early-src-renai-official']['limitations'])
        self.assertIn('3月3日', self.sources['early-src-platinum-official']['supports'])
        self.assertIn('2012年7月25日', self.sources['early-src-platinum-disc']['supports'])
        self.assertEqual(self.by_id['early-love-circulation']['origin']['date'], None)
        self.assertIsNone(self.by_id['early-platinum-disco']['origin']['date'])

    def test_upgraded_meanings_are_available_to_default_search(self):
        from atlas import search
        identifiers = (
            'early-german-orthopedics', 'early-lancer-luck', 'early-nico-nico-ni',
            'early-red-blue-cp', 'early-god-sync', 'early-little-education',
            'early-source-of-all', 'early-dali', 'early-downfall', 'early-geping',
            'early-cirno-classroom', 'early-food-princess', 'early-love-circulation',
            'early-millennium-food-song', 'early-platinum-disco',
            'early-senbonzakura', 'early-skate-shoes',
        )
        for identifier in identifiers:
            with self.subTest(identifier=identifier):
                entry = self.by_id[identifier]
                result = search(self.entries, entry['term'])
                self.assertIn(identifier, [row['entry']['id'] for row in result['results']])

    def test_verified_records_with_unknown_dates_remain_queued(self):
        queued = {row['entry_id'] for row in matrix()['research_queue']}
        unknown = [entry for entry in self.entries
                   if entry['evidence_status'] == 'verified' and entry['origin']['date'] is None]
        self.assertTrue(unknown)
        for entry in unknown:
            with self.subTest(identifier=entry['id']):
                self.assertIn(entry['id'], queued)
        self.assertNotIn('early-senbonzakura', queued)

    def test_shared_source_reading_range_is_synchronized(self):
        source = self.sources['early-src-guichu-history']
        self.assertEqual(source['access_level'], 'full')
        entry = self.by_id['early-hebei']
        self.assertNotIn('摘要', entry['notes'])
        for ref in entry['evidence']:
            if ref['source_id'] == source['id']:
                self.assertNotIn('摘要', ref['note'])


    def test_hiyori_dub_distinguishes_fan_localization_from_original_dialogue(self):
        entry = self.by_id['early-hiyori-dub']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('本土化版本', entry['meaning'])
        self.assertIn('并非按日文原文逐句翻译', entry['origin']['summary'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-hiyori-interview']['claims'])
        self.assertEqual(self.sources['early-src-hiyori-nanfang-2010']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-hiyori-beijing-2010']['access_level'], 'full')

    def test_hiyori_dub_has_a_dated_bilibili_collection_record(self):
        entry = self.by_id['early-hiyori-dub']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-hiyori-bili']['claims'])
        self.assertEqual(self.sources['early-src-hiyori-bili']['access_level'], 'metadata')
        self.assertIn('2014-04-18', self.sources['early-src-hiyori-bili']['supports'])
        self.assertIn('不能据此确认B站最早上传', entry['notes'])
        for source_id in (
            'early-src-hiyori-interview',
            'early-src-hiyori-nanfang-2010',
            'early-src-hiyori-beijing-2010',
        ):
            self.assertNotIn('platform_usage', refs[source_id]['claims'])
        self.assertEqual(refs['early-src-hiyori-bili']['claims'], ['platform_usage', 'date'])

    def test_kugimiya_syndrome_is_a_fandom_term_not_a_medical_condition(self):
        entry = self.by_id['early-kugimiya-syndrome']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('粉丝文化', entry['meaning'])
        self.assertIn('并非医学诊断', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['early-src-kugimiya-360-2017']['claims'])
        self.assertEqual(self.sources['early-src-kugimiya-360-2017']['access_level'], 'full')

    def test_kugimiya_syndrome_has_dated_2008_chinese_community_records(self):
        entry = self.by_id['early-kugimiya-syndrome']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['early-src-kugimiya-cari-2008-may']['claims'])
        self.assertIn('meaning', refs['early-src-kugimiya-cari-2008-sep']['claims'])
        self.assertIn('2008年5月30日', self.sources['early-src-kugimiya-cari-2008-may']['supports'])
        self.assertIn('2008年9月17日', self.sources['early-src-kugimiya-cari-2008-sep']['supports'])
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('原始告示', entry['origin']['summary'])

    def test_kugimiya_syndrome_has_early_bilibili_indexed_use_without_claiming_first_use(self):
        entry = self.by_id['early-kugimiya-syndrome']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-kugimiya-bili-2010-tag']['claims'])
        self.assertNotIn('date', refs['early-src-kugimiya-bili-2010-tag']['claims'])
        self.assertEqual(self.sources['early-src-kugimiya-bili-2010-tag']['access_level'], 'metadata')
        self.assertIn('视频上传日期与当前标签添加日期不是同一事实', self.sources['early-src-kugimiya-bili-2010-tag']['limitations'])
        self.assertNotIn('early-src-kugimiya-bili-2010-index', self.sources)

    def test_madoka_contract_has_full_original_line_and_broadcast_year_sources(self):
        entry = self.by_id['early-madoka-contract']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('僕と契約して魔法少女になってよ！', entry['origin']['summary'])
        self.assertEqual(entry['origin']['date'], '2011')
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertNotIn('origin', refs['early-src-madoka-official-ep1']['claims'])
        self.assertIn('origin', refs['early-src-madoka-original-tv-ep1']['claims'])
        self.assertIn('origin', refs['early-src-madoka-mangapedia-quote-2017']['claims'])
        self.assertIn('原TV动画第1话正式标题', entry['origin']['summary'])
        self.assertIn('TV Edition', entry['origin']['summary'])
        self.assertIn('夢の中で逢った、ような', self.sources['early-src-madoka-original-tv-ep1']['supports'])
        self.assertIn('后来的TV Edition', self.sources['early-src-madoka-official-ep1']['limitations'])
        self.assertIn('第1话', self.sources['early-src-madoka-mangapedia-quote-2017']['supports'])
        self.assertIn('date', refs['early-src-madoka-nitroplus-2011']['claims'])
        self.assertEqual(self.sources['early-src-madoka-official-ep1']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-madoka-nitroplus-2011']['access_level'], 'full')

    def test_madoka_contract_has_chinese_template_and_bilibili_usage_evidence(self):
        entry = self.by_id['early-madoka-contract']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['early-src-madoka-hujiang-2014']['claims'])
        self.assertNotIn('platform_usage', refs['early-src-madoka-netbuzz-2011']['claims'])
        self.assertNotIn('platform_usage', refs['early-src-madoka-hujiang-2014']['claims'])
        self.assertIn('platform_usage', refs['early-src-madoka']['claims'])
        self.assertEqual(self.sources['early-src-madoka']['access_level'], 'full')
        self.assertIn('B站', self.sources['early-src-madoka']['supports'])
        self.assertIn('中文最早译本', entry['notes'])

    def test_nice_boat_has_contemporaneous_origin_and_spread_sources(self):
        entry = self.by_id['early-nice-boat']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertEqual(entry['origin']['date'], '2007')
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-niceboat-hatena-2007']['claims'])
        self.assertEqual(self.sources['early-src-niceboat-hatena-2007']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-niceboat-gigazine-2009']['access_level'], 'full')
        self.assertIn('4chan原始讨论串', entry['notes'])

    def test_nice_boat_has_a_bilibili_hosted_usage_record_without_claiming_early_bilibili_origin(self):
        entry = self.by_id['early-nice-boat']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-niceboat-bili-2020']['claims'])
        self.assertEqual(self.sources['early-src-niceboat-bili-2020']['access_level'], 'full')
        self.assertIn('不证明该梗在B站的最早投稿', self.sources['early-src-niceboat-bili-2020']['limitations'])
        self.assertIn('B站早期投稿/弹幕记录', entry['notes'])

    def test_nico_phrase_distinguishes_early_variant_from_standardized_form(self):
        entry = self.by_id['early-nico-nico-ni']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('にこにこにー', entry['origin']['summary'])
        self.assertIn('にっこにっこにー', entry['origin']['summary'])
        self.assertEqual(self.sources['early-src-nico-origin-analysis-2020']['access_level'], 'full')

    def test_nico_phrase_has_dated_early_bilibili_usage_records(self):
        entry = self.by_id['early-nico-nico-ni']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertNotIn('platform_usage', refs['early-src-nico-2013-event-report']['claims'])
        self.assertNotIn('platform_usage', refs['early-src-nico-event']['claims'])
        self.assertIn('platform_usage', refs['early-src-nico-bili-2013']['claims'])
        self.assertIn('platform_usage', refs['early-src-nico-bili-2014']['claims'])
        self.assertEqual(self.sources['early-src-nico-bili-2013']['access_level'], 'metadata')
        self.assertEqual(self.sources['early-src-nico-bili-2014']['access_level'], 'metadata')
        self.assertIn('2013年9月24日', self.sources['early-src-nico-bili-2013']['supports'])
        self.assertIn('2014年4月21日', self.sources['early-src-nico-bili-2014']['supports'])

    def test_mami_phrase_has_official_episode_and_broadcast_sources(self):
        entry = self.by_id['early-nothing-to-fear']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertEqual(entry['origin']['date'], '2011')
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-mami-official-ep3']['claims'])
        self.assertIn('date', refs['early-src-mami-nitroplus-2011']['claims'])
        self.assertEqual(self.sources['early-src-mami-official-ep3']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-mami-nitroplus-2011']['access_level'], 'full')

    def test_mami_phrase_is_not_misattributed_as_her_last_words(self):
        entry = self.by_id['early-nothing-to-fear']
        self.assertIn('ティロ・フィナーレ', entry['origin']['summary'])
        self.assertIn('真正临终前', entry['origin']['summary'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-mami-bili-article-2021']['claims'])
        self.assertEqual(self.sources['early-src-mami-bili-article-2021']['access_level'], 'full')

    def test_nyanpasu_has_creator_and_production_explanations(self):
        entry = self.by_id['early-nyanpasu']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('最初绘制的故事原计划作为第1话', entry['origin']['summary'])
        self.assertIn('正式刊载时成为第2话', entry['origin']['summary'])
        self.assertIn('后来作为原作第2话刊载', self.sources['early-src-nyanpasu-febri-creator']['supports'])
        self.assertEqual(self.sources['early-src-nyanpasu-febri-creator']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-nyanpasu-mantan-2013']['access_level'], 'full')

    def test_nyanpasu_has_official_award_and_early_bilibili_usage(self):
        entry = self.by_id['early-nyanpasu']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('date', refs['early-src-nyanpasu-kadokawa-award-2013']['claims'])
        self.assertNotIn('platform_usage', refs['early-src-nyanpasu-kadokawa-award-2013']['claims'])
        self.assertNotIn('platform_usage', refs['early-src-nyanpasu']['claims'])
        self.assertIn('platform_usage', refs['early-src-nyanpasu-bili-2013']['claims'])
        self.assertEqual(self.sources['early-src-nyanpasu-bili-2013']['access_level'], 'metadata')
        self.assertIn('2013年12月14日', self.sources['early-src-nyanpasu-bili-2013']['supports'])

class MidEraEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, cls.metadata = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_supported_queue_entries_are_available_to_default_search(self):
        from atlas import search
        identifiers = (
            'early-kuroko', 'mid-face-position', 'mid-thanks-treat', 'mid-excellent',
            'mid-forgive', 'mid-good-grief', 'mid-heart-pierced', 'mid-i-can',
            'mid-landlord-son', 'mid-lawyer-letter', 'mid-main-start',
            'mid-standard-ending', 'mid-take-photo', 'mid-teary', 'mid-welcome-home',
            'mid-famous-scene', 'mid-rich-power', 'mid-such-operation',
            'mid-mianjin-family', 'mid-nianshi-king', 'mid-no-work',
            'mid-soul-injection', 'mid-pretty-warning', 'mid-shadow-lord',
            'mid-battle-song', 'mid-call', 'mid-deja-vu', 'mid-different-song',
            'mid-singing-awe', 'mid-skr',
        )
        for identifier in identifiers:
            with self.subTest(identifier=identifier):
                entry = self.by_id[identifier]
                result = search(self.entries, entry['term'])
                self.assertIn(identifier, [row['entry']['id'] for row in result['results']])

    def test_candidate_filter_is_independent_of_a_corpus_status_change(self):
        from copy import deepcopy
        from atlas import search
        entries = deepcopy(self.entries)
        entry = next(row for row in entries if row['id'] == 'early-kuroko')
        entry['evidence_status'] = 'candidate'
        result = search(entries, entry['term'])
        self.assertNotIn(entry['id'], [row['entry']['id'] for row in result['results']])
        self.assertGreaterEqual(result['candidate_matches_excluded'], 1)
        result = search(entries, entry['term'], include_candidates=True)
        self.assertIn(entry['id'], [row['entry']['id'] for row in result['results']])

    def test_partial_without_meaning_evidence_is_rejected_without_writing(self):
        from copy import deepcopy
        from update import UpdateError, digest_record, fingerprint, plan
        original = self.by_id['early-kuroko']
        replacement = deepcopy(original)
        replacement['evidence'] = [
            ref for ref in replacement['evidence'] if 'meaning' not in ref['claims']
        ]
        before = fingerprint(ROOT)
        proposal = {
            'format': 'bilibili-meme-atlas-update/v1',
            'base_manifest_sha256': before,
            'checked_at': self.metadata['knowledge_cutoff'],
            'sources': [],
            'entries': [{'action': 'replace', 'before_sha256': digest_record(original),
                         'record': replacement}],
        }
        with self.assertRaisesRegex(UpdateError, '释义'):
            plan(ROOT, proposal)
        self.assertEqual(fingerprint(ROOT), before)

    def test_related_labels_remain_searchable_without_becoming_exact_aliases(self):
        from atlas import get_entries, search
        cases = (
            ('mid-forgive', '原谅色'),
            ('mid-rich-power', '为所欲为'),
            ('mid-no-work', '窃格瓦拉'),
        )
        for identifier, label in cases:
            with self.subTest(identifier=identifier, label=label):
                entry = self.by_id[identifier]
                self.assertNotIn(label, entry['aliases'])
                self.assertIn(label, entry['tags'])
                self.assertNotIn(identifier, [row['id'] for row in get_entries(self.entries, label)])
                result = search(self.entries, label)
                self.assertIn(identifier, [row['entry']['id'] for row in result['results']])

    def test_danmaku_meanings_retain_context_and_polarity(self):
        self.assertIn('弹幕颜色', self.by_id['mid-face-position']['meaning'])
        self.assertIn('美食', self.by_id['mid-battle-song']['meaning'])
        self.assertIn('调侃', self.by_id['mid-singing-awe']['meaning'])
        self.assertIn('不是打电话', self.by_id['mid-call']['meaning'])
        self.assertIn('竹鼠', self.by_id['mid-pretty-warning']['meaning'])

    def test_remix_and_source_material_have_separate_creators(self):
        entry = self.by_id['mid-nianshi-king']
        for name in ('小可儿', '赵本山', '疯猴PME'):
            self.assertIn(name, entry['origin']['summary'])
        self.assertEqual(entry['origin']['bilibili_role'], 'adaptation')
        self.assertEqual(entry['origin']['date'], '2018-02-11')
        reference = next(ref for ref in entry['evidence']
                         if ref['source_id'] == 'mid-src-nianshi-authors')
        self.assertNotIn('date', reference['claims'])
        self.assertEqual(self.sources['mid-src-nianshi']['access_level'], 'metadata')

    def test_representative_publication_and_event_dates_are_not_coining_dates(self):
        self.assertIsNone(self.by_id['mid-mianjin-family']['origin']['date'])
        self.assertIn('2018年3月23日投稿', self.by_id['mid-mianjin-family']['origin']['summary'])
        self.assertIn('不是原选秀', self.by_id['mid-mianjin-family']['origin']['summary'])
        self.assertEqual(self.by_id['mid-lawyer-letter']['origin']['date'], '2019-04-12')
        self.assertIn('不是短语', self.by_id['mid-lawyer-letter']['notes'])
        self.assertIsNone(self.by_id['mid-welcome-home']['origin']['date'])
        self.assertIsNone(self.by_id['mid-good-grief']['origin']['date'])

    def test_song_composition_performance_and_platform_dates_remain_distinct(self):
        deja = self.by_id['mid-deja-vu']
        self.assertIsNone(deja['origin']['date'])
        source = self.sources['mid-src-dejavu-rodgers-interview']
        self.assertIn('1997', source['supports'])
        self.assertIn('创作', source['limitations'])
        self.assertIn('不等同', source['limitations'])
        different = self.by_id['mid-different-song']
        self.assertIn('大壮演唱', different['origin']['summary'])
        self.assertIn('高进作曲', different['origin']['summary'])
        self.assertEqual(self.sources['mid-src-different-credits']['access_level'], 'metadata')
        self.assertEqual(different['evidence_status'], 'partial')

    def test_shared_source_body_support_and_existing_reference_note_agree(self):
        self.assertEqual(self.sources['mid-src-2017-publisher']['access_level'], 'full')
        entry = self.by_id['mid-prawn']
        reference = next(ref for ref in entry['evidence']
                         if ref['source_id'] == 'mid-src-2017-publisher')
        self.assertIn('正文', reference['note'])
        self.assertNotIn('摘要', reference['note'])
        self.assertEqual(self.sources['mid-src-kubenchina']['access_level'], 'full')
        reference = next(ref for ref in self.by_id['mid-mianjin-family']['evidence']
                         if ref['source_id'] == 'mid-src-kubenchina')
        self.assertEqual(set(reference['claims']), {'meaning', 'origin', 'platform_usage'})

    def test_unresolved_first_dates_remain_in_research_queue(self):
        queued = {row['entry_id'] for row in matrix()['research_queue']}
        for identifier in ('mid-no-work', 'mid-pretty-warning', 'mid-deja-vu'):
            with self.subTest(identifier=identifier):
                entry = self.by_id[identifier]
                self.assertEqual(entry['evidence_status'], 'verified')
                self.assertIsNone(entry['origin']['date'])
                self.assertIn(identifier, queued)


class AkarinQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_akarin_has_full_origin_and_meaning_sources(self):
        entry = self.by_id['early-akarin']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('赤座灯里', entry['meaning'])
        self.assertIn('存在感低', entry['meaning'])
        self.assertIn('日文名「あかり」的读音', entry['meaning'])
        self.assertIn('剧情笑点使这一称呼引申', entry['meaning'])
        self.assertNotIn('因其作为主角', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-akarin-bili-guide']['claims'])
        self.assertIn('meaning', refs['early-src-akarin-360-2015']['claims'])
        self.assertEqual(self.sources['early-src-akarin-bili-guide']['access_level'], 'full')
        self.assertIn('日文名「あかり」的发音', self.sources['early-src-akarin-bili-guide']['supports'])
        self.assertIn('剧情笑点又使该称呼引申', self.sources['early-src-akarin-bili-guide']['supports'])

    def test_akarin_has_a_dated_early_bilibili_example_without_claiming_first_use(self):
        entry = self.by_id['early-akarin']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-akarin-bili-2011']['claims'])
        self.assertEqual(self.sources['early-src-akarin-bili-2011']['access_level'], 'metadata')
        self.assertEqual(self.sources['early-src-akarin-bili-2011']['url'], 'https://www.bilibili.com/video/BV1Rx411c7GK/')
        self.assertIn('2011年8月13日', self.sources['early-src-akarin-bili-2011']['supports'])
        self.assertIn('2011年8月13日', entry['notes'])
        self.assertIn('B站最早用例与精确起源日期未知', entry['notes'])
        self.assertEqual(self.sources['early-src-akarin-bili-2011']['title'], '【猎奇】阿卡林葬礼会场')
        self.assertIsNone(entry['origin']['date'])


class CirnoNineQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_cirno_nine_is_grounded_in_the_original_manual(self):
        entry = self.by_id['early-cirno-nine']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('琪露诺', entry['meaning'])
        self.assertIn('第9项写作“バカ”', entry['origin']['summary'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-cirno-manual']['claims'])
        self.assertEqual(self.sources['early-src-cirno-manual']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-cirno-touhou-media']['access_level'], 'full')

    def test_cirno_nine_has_a_dated_early_bilibili_usage_record(self):
        entry = self.by_id['early-cirno-nine']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-cirno-bili-2010']['claims'])
        self.assertEqual(self.sources['early-src-cirno-bili-2010']['access_level'], 'metadata')
        self.assertIn('2010年9月6日', self.sources['early-src-cirno-bili-2010']['supports'])
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('中文首创者、B站最早用例及精确起源日期未知', entry['notes'])
        self.assertEqual(self.sources['early-src-cirno-bili-2010']['title'], '【NICO老物】DXM ⑨destiny～最強チルノのターン')
        self.assertEqual(self.sources['early-src-cirno-forum-2009']['access_level'], 'full')
        self.assertIn('2008年6月16日发表', self.sources['early-src-cirno-forum-2009']['supports'])
        self.assertIn('2009年10月16日编辑', self.sources['early-src-cirno-forum-2009']['supports'])
        self.assertIn('2008年发表和2009年编辑时间', entry['notes'])
        self.assertNotIn('platform_usage',
                         refs['early-src-cirno-forum-2009']['claims'])


class CoachBasketballQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_coach_phrase_has_full_original_scene_and_template_sources(self):
        entry = self.by_id['early-coach-learn']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('バスケがしたいです', entry['origin']['summary'])
        self.assertIn('教练，我想XXX', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-coach-hujiang-2013']['claims'])
        self.assertIn('meaning', refs['early-src-coach-sina-2022']['claims'])
        self.assertEqual(self.sources['early-src-coach-hujiang-2013']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-coach-sina-2022']['access_level'], 'full')

    def test_coach_phrase_has_a_dated_early_bilibili_usage_record(self):
        entry = self.by_id['early-coach-learn']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-coach-bili-2014']['claims'])
        self.assertEqual(self.sources['early-src-coach-bili-2014']['access_level'], 'full')
        self.assertIn('2014年1月2日', self.sources['early-src-coach-bili-2014']['supports'])
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('尚未定位中文首创者', entry['notes'])


class FffGroupQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_fff_group_is_distinguished_from_anime_adaptation(self):
        entry = self.by_id['early-fff']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('异端审问会·FFF团', entry['meaning'])
        self.assertIn('动画改编中的火刑', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['early-src-fff-kadokawa-spinout']['claims'])
        self.assertEqual(self.sources['early-src-fff-kadokawa-spinout']['access_level'], 'full')
        self.assertEqual(self.sources['early-src-fff-novel4']['access_level'], 'full')

    def test_fff_group_separates_video_upload_and_current_tags(self):
        entry = self.by_id['early-fff']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-fff-bili-2010']['claims'])
        self.assertNotIn('date', refs['early-src-fff-bili-2010']['claims'])
        self.assertIn('date', refs['early-src-fff-novel4']['claims'])
        self.assertIn('date', refs['early-src-fff-blog-2010']['claims'])
        self.assertIn('标签添加日期未知', entry['origin']['summary'])
        self.assertIn('标签添加日期未知', entry['notes'])
        self.assertEqual(self.sources['early-src-fff-bili-2010']['checked_at'], '2026-11-10')
        self.assertIn('02:51:36', self.sources['early-src-fff-bili-2010']['supports'])
        self.assertIn('标签添加日期未知', self.sources['early-src-fff-bili-2010']['limitations'])
        self.assertEqual(self.sources['early-src-fff-bili-2010']['access_level'], 'metadata')
        self.assertIn('2010年1月24日', self.sources['early-src-fff-bili-2010']['supports'])
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('仍未通过原作正文', entry['notes'])
        self.assertIn('标签', self.sources['early-src-fff-bili-2010']['supports'])
        self.assertNotIn('简介', self.sources['early-src-fff-bili-2010']['supports'])
        self.assertNotIn('platform_usage',
                         refs['early-src-fff-blog-2010']['claims'])


class GermanOrthopedicsQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_german_orthopedics_distinguishes_blood_relation_and_pseudo_siblings(self):
        entry = self.by_id['early-german-orthopedics']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('有血缘关系', entry['meaning'])
        self.assertIn('伪骨科', entry['meaning'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['early-src-german-wiktionary']['claims'])
        self.assertIn('meaning', refs['early-src-german-bili-2018']['claims'])
        self.assertEqual(self.sources['early-src-german-bili-2018']['access_level'], 'full')
        self.assertIn('不能确认事件真实性', entry['origin']['summary'])

    def test_german_orthopedics_separates_video_upload_and_current_tags(self):
        entry = self.by_id['early-german-orthopedics']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('platform_usage', refs['early-src-german-bili-2015']['claims'])
        self.assertNotIn('date', refs['early-src-german-bili-2015']['claims'])
        self.assertIn('platform_usage', refs['early-src-german-bili-2018']['claims'])
        self.assertIn('标签添加日期未知', entry['origin']['summary'])
        self.assertIn('标签添加日期未知', entry['notes'])
        self.assertEqual(self.sources['early-src-german-bili-2015']['checked_at'], '2026-11-10')
        self.assertIn('13:26:18', self.sources['early-src-german-bili-2015']['supports'])
        self.assertIn('德国骨科欢迎您', self.sources['early-src-german-bili-2015']['supports'])
        self.assertNotIn('与“德国骨科”', self.sources['early-src-german-bili-2015']['supports'])
        self.assertIn('标签添加日期未知', self.sources['early-src-german-bili-2015']['limitations'])
        self.assertEqual(self.sources['early-src-german-bili-2015']['access_level'], 'metadata')
        self.assertIn('2015年10月10日', self.sources['early-src-german-bili-2015']['supports'])
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('原始微博帖', entry['notes'])
        self.assertIn('标签', self.sources['early-src-german-bili-2015']['supports'])
        self.assertNotIn('简介', self.sources['early-src-german-bili-2015']['supports'])
class QueueIndividualEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_gold_content_separates_current_title_from_publication_date(self):
        entry = self.by_id['recent-gold-content']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['recent-src-gold-ccnu']['claims'])
        self.assertEqual(self.sources['recent-src-gold-ccnu']['access_level'], 'full')
        self.assertIn('platform_usage', refs['recent-src-gold-bili']['claims'])
        source = self.sources['recent-src-gold-bili']
        self.assertIn('当前标题', source['supports'])
        self.assertIn('投稿日期为2024年12月16日', source['supports'])
        self.assertIn('标题历史', source['limitations'])
        self.assertEqual(set(refs['recent-src-gold-bili']['claims']), {'platform_usage'})
        self.assertIsNone(entry['origin']['date'])

    def test_hmm_sound_and_visual_provenance_are_distinct(self):
        entry = self.by_id['extra-hmm-scream']
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('origin', refs['extra-src-bili-three-hum']['claims'])
        self.assertEqual(self.sources['extra-src-bili-three-hum']['access_level'], 'full')
        self.assertIn('音轨', self.sources['extra-src-bili-three-hum']['supports'])
        self.assertIn('黑雷霆', self.sources['extra-src-bili-three-hum']['supports'])
        self.assertEqual(entry['origin']['bilibili_role'], 'imported')
        self.assertIn('【ホモ雷普全書】', self.sources['extra-src-bili-three-hum']['title'])
        self.assertEqual(self.sources['extra-src-bili-three-hum']['publisher'], '饃王ALocn／B站专栏')
        self.assertIn('首发日期保留未知', self.sources['extra-src-bili-three-hum']['limitations'])
        self.assertNotIn('不复述或链接', self.sources['extra-src-bili-three-hum']['limitations'])



class QueueFrontEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_real_person_usage_is_tied_to_the_actual_program(self):
        entry = self.by_id['recent-real-person']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('《马上有奇迹》', entry['origin']['summary'])
        self.assertIn('首创来源', entry['notes'])
        self.assertEqual(self.sources['recent-src-gala26-program']['access_level'], 'full')
        references = {item['source_id']: item for item in entry['evidence']}
        self.assertEqual(set(references['recent-src-gala26-program']['claims']), {'platform_usage'})
        self.assertIn('2026年2月16日', self.sources['recent-src-gala26']['supports'])

    def test_world_tour_meaning_is_limited_to_creator_described_ai_video(self):
        entry = self.by_id['recent-26-world-tour']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('音乐是否由AI生成须按具体作品判断', entry['meaning'])
        self.assertEqual(self.sources['recent-src-26-tour-michael']['access_level'], 'full')
        self.assertIn('首创者和模板首次形成日期未知', entry['notes'])
        self.assertIn('作者在说明中', entry['notes'])
        self.assertNotIn('可确认其为AI视频', entry['notes'])
        self.assertIn('作者在公开说明中', self.sources['recent-src-26-tour-michael']['supports'])
        self.assertIn('标题包含', self.sources['recent-src-26-tour-huangrenxun']['supports'])
        self.assertIn('公开简介为空', self.sources['recent-src-26-tour-huangrenxun']['limitations'])
        self.assertIn('《Billie Jean》x《朋友的酒》', self.sources['recent-src-26-tour-michael']['title'])
        self.assertTrue(self.sources['recent-src-26-tour-huangrenxun']['title'].endswith('【AI MV大赛】'))

    def test_green_cat_records_a_locatable_creator_post_without_claiming_first_origin(self):
        entry = self.by_id['recent-green-alien-cat']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('2026年3月8日', entry['origin']['summary'])
        self.assertEqual(self.sources['recent-src-green-cat-original-post']['access_level'], 'snippet')
        self.assertIn('绿色外星猫形象的首创者', entry['notes'])
        self.assertIn('评论添加日期未知', entry['origin']['summary'])
        self.assertIn('共舞', ' '.join(entry['usage']['contexts']))
        creator = self.sources['recent-src-green-cat-original-post']
        self.assertIn('2026年3月8日', creator['supports'])
        self.assertIn('@蹦跶的阿夏', creator['supports'])
        original_post = next(ref for ref in entry['evidence']
                             if ref['source_id'] == 'recent-src-green-cat-original-post')
        self.assertNotIn('platform_usage', original_post['claims'])
        self.assertNotIn('合成', creator['supports'])
        sina = next(ref for ref in entry['evidence'] if ref['source_id'] == 'recent-src-green-cat')
        self.assertEqual(sina['claims'], ['meaning'])
        self.assertNotIn('3月27日', sina['note'])




class RealPersonQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_real_person_has_full_contextual_meaning_source(self):
        entry = self.by_id['recent-real-person']
        self.assertEqual(entry['evidence_status'], 'partial')
        self.assertIn('参与直播', entry['meaning'])
        self.assertIn('共同在场', entry['meaning'])
        self.assertEqual(entry['usage']['avoid'], ['把观众弹幕当作《马上有奇迹》的节目台词'])
        refs = {ref['source_id']: ref for ref in entry['evidence']}
        self.assertIn('meaning', refs['recent-src-real-person-context']['claims'])
        self.assertEqual(self.sources['recent-src-real-person-context']['access_level'], 'full')
        self.assertIsNone(entry['origin']['date'])
        self.assertIn('首创来源', entry['notes'])
        context = self.sources['recent-src-real-person-context']
        self.assertIn('妈妈我上电视了', context['supports'])
        self.assertNotIn('看得见我吗', context['supports'])

class AlsoDrunkQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry["id"]: entry for entry in cls.entries}

    def test_also_drunk_origin_claims_and_bilibili_usage_are_scoped(self):
        entry = self.by_id["early-also-drunk"]
        contexts = entry["usage"]["contexts"]
        self.assertIn("反讽或嘲讽", contexts)
        self.assertNotIn("自嘲", contexts)
        refs = {ref["source_id"]: set(ref["claims"]) for ref in entry["evidence"]}

        self.assertIn("meaning", refs["early-src-2014-memes"])
        self.assertIn("origin", refs["early-src-2014-memes"])
        self.assertIn("origin", refs["early-src-2014-list"])
        self.assertNotIn("date", refs["early-src-2014-list"])
        for source_id in (
            "early-src-also-drunk-cyol-2014",
            "early-src-also-drunk-jiemian-2014",
            "early-src-also-drunk-chinanews-2015",
            "early-src-also-drunk-xinhua-2015",
            "early-src-also-drunk-dota-paper-2015",
        ):
            self.assertIn("origin", refs[source_id])
            self.assertEqual(self.sources[source_id]["access_level"], "full")

        september = self.sources["early-src-also-drunk-bili-2014-09"]
        november = self.sources["early-src-also-drunk-bili-2014-11"]
        self.assertEqual((september["source_type"], september["access_level"]), ("primary", "snippet"))
        self.assertIn("2014年9月13日", september["supports"])
        self.assertIn("检索索引", september["limitations"])
        self.assertEqual((november["source_type"], november["access_level"]), ("primary", "metadata"))
        self.assertIn("2014年11月30日", november["supports"])
        self.assertIn("未读取视频", november["limitations"])
        self.assertIn("platform_usage", refs[september["id"]])
        self.assertIn("platform_usage", refs[november["id"]])

        self.assertIsNone(entry["origin"]["date"])
        self.assertEqual(entry["origin"]["precision"], "unknown")
        self.assertEqual(entry["origin"]["bilibili_role"], "uncertain")
        self.assertEqual(entry["evidence_status"], "partial")
        self.assertIn("武汉方言", entry["origin"]["summary"])
        self.assertIn("DOTA", entry["origin"]["summary"])
        self.assertIn("令狐冲", entry["origin"]["summary"])
        self.assertIn("东来东往", entry["origin"]["summary"])

        community_2014 = next(
            cell for cell in matrix()["cells"]
            if cell["year"] == 2014 and cell["category"] == "community"
        )
        self.assertNotIn("early-also-drunk", community_2014["date_supported_entry_ids"])
        queued = next(
            row for row in matrix()["research_queue"]
            if row["entry_id"] == "early-also-drunk"
        )
        self.assertEqual(queued["missing_full_claims"], ["platform_usage"])
        self.assertEqual(queued["date_precision"], "unknown")

class CityPlayQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry["id"]: entry for entry in cls.entries}
        rights = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        cls.rights = {item["source_id"]: item for item in rights["sources"]}

    def test_city_play_identity_meaning_and_usage_boundary(self):
        entry = self.by_id["early-city-play"]
        self.assertEqual(entry["term"], "你们城里人真会玩")
        self.assertEqual(entry["aliases"], ["城会玩"])
        self.assertEqual((entry["category"], entry["era"], entry["lifecycle"]), ("community", "2009-2015", "classic"))
        self.assertIn("稳定缩略形式", entry["meaning"])
        self.assertIn("讽刺吐槽", entry["meaning"])
        self.assertIn("欣赏或佩服", entry["meaning"])
        self.assertIn("对新奇或令人费解行为的惊讶", entry["usage"]["contexts"])
        self.assertIn("不要把城乡身份当作优劣标准", entry["usage"]["avoid"][0])
        self.assertIn("城会玩", entry["usage"]["example"])

    def test_city_play_origin_is_unknown_and_media_accounts_are_not_first_posts(self):
        entry = self.by_id["early-city-play"]
        self.assertIsNone(entry["origin"]["date"])
        self.assertEqual(entry["origin"]["precision"], "unknown")
        self.assertEqual(entry["origin"]["bilibili_role"], "uncertain")
        self.assertEqual(entry["evidence_status"], "partial")
        for clue in ("农村老汉", "吴亦凡", "张馨予", "湖北卷"):
            self.assertIn(clue, entry["origin"]["summary"])
        refs = {ref["source_id"]: set(ref["claims"]) for ref in entry["evidence"]}
        self.assertIn("meaning", refs["early-src-city-play-xinhua-2015"])
        self.assertIn("origin", refs["early-src-city-play-xinhua-2015"])
        self.assertIn("origin", refs["early-src-city-play-yilin-2015"])
        self.assertIn("meaning", refs["early-src-city-play-yilin-2015"])
        yilin = self.sources["early-src-city-play-yilin-2015"]
        self.assertIn("赞美", yilin["supports"])
        self.assertIn("奇思妙想", yilin["supports"])
        self.assertIn("创意点亮了庸常", yilin["supports"])
        self.assertIn("生活的艺术家", yilin["supports"])
        self.assertIn("origin", refs["early-src-city-play-cns-2015"])
        self.assertIn("origin", refs["early-src-2015-list"])
        self.assertNotIn("date", refs["early-src-2015-list"])

        xinhua = self.sources["early-src-city-play-xinhua-2015"]
        self.assertEqual((xinhua["source_type"], xinhua["access_level"]), ("secondary", "full"))
        self.assertIn("缩写", xinhua["supports"])
        self.assertIn("湖北卷", xinhua["supports"])
        yilin = self.sources["early-src-city-play-yilin-2015"]
        self.assertEqual((yilin["source_type"], yilin["access_level"]), ("secondary", "snippet"))
        self.assertIn("相传", yilin["supports"])
        self.assertIn("登录APP", yilin["limitations"])
        cns = self.sources["early-src-city-play-cns-2015"]
        self.assertIn("你们城里人真会闹", cns["supports"])
        self.assertIn("不等于", cns["limitations"])
        people = self.sources["early-src-2015-list"]
        self.assertEqual(people["access_level"], "snippet")
        self.assertEqual(people["source_type"], "secondary")
        self.assertIn("最后一刻落选", people["supports"])
        self.assertIn("作为候选词", people["supports"])
        self.assertIn("编辑部", people["supports"])
        self.assertIn("城乡对立", people["supports"])
        self.assertIn("未进入最终十条名单", people["supports"])
        self.assertIn("不支持", people["limitations"])
        self.assertNotIn("列入当年网络流行语", people["supports"])

    def test_city_play_award_is_distinct_from_shortlist_and_not_an_origin_date(self):
        entry = self.by_id["early-city-play"]
        evidence = {ref["source_id"]: ref for ref in entry["evidence"]}
        source_id = "early-src-city-play-chinese-review-2015"
        source = self.sources[source_id]
        self.assertEqual((source["source_type"], source["access_level"]), ("primary", "full"))
        self.assertEqual(source["publisher"], "商务印书馆")
        self.assertEqual(source["url"], "https://www.cp.com.cn/Content/2015/12-22/0011465912.html")
        for key in ("2015年12月21日", "汉语盘点2015", "年度十大网络用语", "你们城里人真会玩"):
            with self.subTest(key=key):
                self.assertIn(key, source["supports"])
                self.assertIn(key, evidence[source_id]["note"])
                self.assertIn(key, entry["origin"]["summary"])
                self.assertIn(key, entry["notes"])
        self.assertEqual(evidence[source_id]["claims"], ["origin"])
        shortlist_note = evidence["early-src-2015-list"]["note"]
        self.assertIn("《咬文嚼字》", shortlist_note)
        self.assertIn("最后一刻落选", shortlist_note)
        self.assertNotIn("汉语盘点2015", shortlist_note)
        self.assertIn("不提供词语起源日期", source["limitations"])
        self.assertIsNone(entry["origin"]["date"])

    def test_shared_2015_list_supports_ranbingluan_circulation_not_meaning(self):
        entry = self.by_id["early-ranbingluan"]
        evidence = {ref["source_id"]: ref for ref in entry["evidence"]}
        people_id = "early-src-2015-list"
        report_id = "early-src-2015-report"
        self.assertEqual(evidence[people_id]["claims"], ["date"])
        self.assertEqual(evidence[report_id]["claims"], ["meaning"])
        self.assertIn("然并卵", self.sources[report_id]["supports"])
        people = self.sources[people_id]
        for claim in ("然并卵", "2015年流行", "因不雅在首轮淘汰"):
            self.assertIn(claim, people["supports"])
        self.assertIn("不提供“然并卵”释义、词源或起源日期", people["limitations"])
        self.assertEqual((entry["origin"]["date"], entry["origin"]["precision"]), (None, "unknown"))

    def test_city_play_bilibili_metadata_is_not_video_content_or_origin_date(self):
        entry = self.by_id["early-city-play"]
        refs = {ref["source_id"]: set(ref["claims"]) for ref in entry["evidence"]}
        june3 = self.sources["early-src-city-play-bili-2015-06-03"]
        june17 = self.sources["early-src-city-play-bili-2015-06-17"]
        recent = self.sources["early-src-city-play-bili-2024"]
        for source in (june3, june17, recent):
            self.assertEqual((source["source_type"], source["access_level"]), ("primary", "metadata"))
            self.assertIn("未读取视频", source["limitations"])
            self.assertIn("platform_usage", refs[source["id"]])
            self.assertNotIn("date", refs[source["id"]])
        api3 = self.sources["early-src-city-play-bili-api-2015-06-03"]
        api17 = self.sources["early-src-city-play-bili-api-2015-06-17"]
        self.assertEqual(api3["url"], "https://api.bilibili.com/x/web-interface/view?bvid=BV18s411U7HG")
        self.assertEqual(api17["url"], "https://api.bilibili.com/x/web-interface/view?bvid=BV1Bs411U74m")
        for api_source in (api3, api17):
            self.assertEqual((api_source["source_type"], api_source["access_level"]), ("primary", "metadata"))
            self.assertIn("data.pubdate=", api_source["supports"])
            self.assertIn("data.ctime=", api_source["supports"])
            self.assertIn("业务语义", api_source["limitations"])
            self.assertIn("不读取视频画面", api_source["limitations"])
            self.assertIn("platform_usage", refs[api_source["id"]])
        self.assertIn("该字段另见独立API元数据来源", june3["limitations"])
        self.assertIn("该字段另见独立API元数据来源", june17["limitations"])
        self.assertNotIn("ctime=", june3["supports"])
        self.assertNotIn("ctime=", june17["supports"])
        self.assertIn("data.ctime=1497390685", api3["supports"])
        self.assertIn("data.pubdate=1433333522", api3["supports"])
        self.assertIn("data.ctime=1497415291", api17["supports"])
        self.assertIn("data.pubdate=1434534061", api17["supports"])
        self.assertIn("2015年6月3日", june3["supports"])
        self.assertIn("2017-06-13 21:51:25 UTC", api3["supports"])
        self.assertIn("2015年6月17日", june17["supports"])
        june17_ref = next(ref for ref in entry["evidence"] if ref["source_id"] == june17["id"])
        self.assertEqual(june17_ref["claims"], ["platform_usage"])
        self.assertIn("标题含完整表达“你们城里人真会玩”", june17_ref["note"])
        self.assertIn("简介使用变体“你们城里人就是会玩”", june17_ref["note"])
        self.assertIn("不支持视频正文", june17_ref["note"])
        self.assertIn("描述字段包含“你们城里人就是会玩”", june17["supports"])
        self.assertIn("data.desc包含“你们城里人就是会玩”", api17["supports"])
        self.assertIn("2017-06-14 04:41:31 UTC", api17["supports"])
        self.assertIn("2024年9月17日", recent["supports"])
        self.assertEqual(refs["early-src-city-play-bili-2024"], {"platform_usage"})
        self.assertIsNone(entry["origin"]["date"])
        self.assertEqual(entry["origin"]["precision"], "unknown")
        self.assertEqual(entry["origin"]["bilibili_role"], "uncertain")

    def test_city_play_sources_have_rights_and_research_queue_stays_at_21(self):
        entry = self.by_id["early-city-play"]
        refs = {ref["source_id"] for ref in entry["evidence"]}
        self.assertEqual(len(refs), len(entry["evidence"]))
        for source_id in (
            "early-src-city-play-xinhua-2015",
            "early-src-city-play-yilin-2015",
            "early-src-city-play-cns-2015",
            "early-src-city-play-chinese-review-2015",
            "early-src-city-play-bili-2015-06-03",
            "early-src-city-play-bili-2015-06-17",
            "early-src-city-play-bili-2024",
            "early-src-city-play-bili-api-2015-06-03",
            "early-src-city-play-bili-api-2015-06-17",
        ):
            self.assertIn(source_id, self.sources)
            right = self.rights[source_id]
            self.assertEqual(right["external_rights"], "retained-by-respective-rightsholders")
            self.assertEqual(right["project_use"], "source-metadata-and-project-authored-claim-support")
            self.assertFalse(right["bundled_full_work"])
            self.assertFalse(right["relicensed_by_project"])

        data = matrix()
        cell = next(c for c in data["cells"] if c["year"] == 2015 and c["category"] == "community")
        self.assertNotIn("early-city-play", cell["date_supported_entry_ids"])
        queued = next(row for row in data["research_queue"] if row["entry_id"] == "early-city-play")
        self.assertEqual(data["research_queue"].index(queued) + 1, 21)
        self.assertEqual(queued["missing_full_claims"], ["platform_usage"])
        self.assertEqual(queued["date_precision"], "unknown")



class DanmuShieldQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(entry for entry in entries if entry["id"] == "early-danmu-shield")
        cls.evidence = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_visual_shielding_and_shared_viewing_support_distinct_claims(self):
        prefix = "early-src-danmu-shield-"
        lexical = self.sources[prefix + "lexical-2017"]
        together = self.sources[prefix + "cowatching-2019"]
        self.assertIn("遮挡恐怖", lexical["supports"])
        self.assertIn("同看者一起发弹幕壮胆", together["supports"])
        self.assertIn("不支持独立词义", together["limitations"])
        for id_ in (prefix + "lexical-2017", prefix + "cowatching-2019"):
            self.assertEqual(self.sources[id_]["access_level"], "full")
            self.assertEqual(self.evidence[id_]["claims"], ["meaning"])
        self.assertIn("部分恐怖观影语境", self.entry["meaning"])

    def test_dated_danmu_are_not_upload_date_or_description(self):
        prefix = "early-src-danmu-shield-"
        cases = (
            ("01", "1321298", "BV1Qs411o7yU", (
                ("弹幕护体", "13.421", 1389744529, "2014-01-15 00:08:49 UTC"),
            )),
            ("03", "1472110", "BV1vs411Z7Mc", (
                ("弹幕护体", "4.126", 1395378118, "2014-03-21 05:01:58 UTC"),
                ("求弹幕护体", "44.695", 1395479100, "2014-03-22 09:05:00 UTC"),
            )),
        )
        for month, cid, bvid, rows in cases:
            with self.subTest(bvid=bvid):
                source_id = prefix + "bili-dm-2014-" + month
                self.assertIn(source_id, self.sources)
                source = self.sources[source_id]
                self.assertEqual(source["url"], f"https://comment.bilibili.com/{cid}.xml")
                self.assertEqual((source["source_type"], source["access_level"]), ("primary", "full"))
                self.assertIn(bvid, source["supports"])
                self.assertEqual(self.evidence[source_id]["claims"], ["platform_usage"])
                for phrase, offset, epoch, sent_at in rows:
                    with self.subTest(bvid=bvid, sent_at=sent_at):
                        self.assertIn(
                            f"“{phrase}”（视频{offset}秒；p 属性第5项{epoch}，{sent_at}）",
                            source["supports"],
                        )
        march = self.sources[prefix + "bili-dm-2014-03"]
        self.assertIn("data.pubdate=1395229756", march["limitations"])
        self.assertIn("2014-03-19 11:49:16 UTC", march["limitations"])
        self.assertIn("现行标题和简介均不含“弹幕护体”", march["limitations"])
        self.assertNotIn(prefix + "2014", self.sources)

    def test_dated_coverage_and_annual_ranking_do_not_fill_origin_gap(self):
        prefix = "early-src-danmu-shield-"
        independent = self.sources[prefix + "ouwan-2014"]
        chart = self.sources[prefix + "annual-2018-wenhui"]
        self.assertIn("2014年11月26日", independent["supports"])
        self.assertNotIn("date", self.evidence[independent["id"]]["claims"])
        self.assertIn("2018年12月27日", chart["supports"])
        self.assertIn("第4", chart["supports"])
        self.assertIn("477065次对应榜首“真实”", chart["limitations"])
        self.assertEqual(self.evidence[chart["id"]]["claims"], ["platform_usage"])
        self.assertEqual(self.entry["evidence_status"], "partial")
        self.assertEqual(self.entry["origin"]["bilibili_role"], "uncertain")
        self.assertIsNone(self.entry["origin"]["date"])

        review = matrix()
        queue = next(row for row in review["research_queue"] if row["entry_id"] == self.entry["id"])
        self.assertEqual(review["research_queue"].index(queue) + 1, 22)
        self.assertEqual(queue["missing_full_claims"], ["origin"])
        self.assertEqual(queue["date_precision"], "unknown")
        for cell in review["cells"]:
            self.assertNotIn(self.entry["id"], cell["date_supported_entry_ids"])

    def test_danmu_shield_sources_link_out_without_bundling_works(self):
        rights = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        by_id = {item["source_id"]: item for item in rights["sources"]}
        for id_ in self.evidence:
            with self.subTest(source_id=id_):
                self.assertEqual(by_id[id_]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(by_id[id_]["bundled_full_work"])
                self.assertFalse(by_id[id_]["relicensed_by_project"])


class FireBeforeQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(entry for entry in entries if entry["id"] == "early-fire-before")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_forum_spellings_follow_individual_reply_dates(self):
        cases = (
            ("forum-literal-2012", 497656, 34513, "2012-05-12 10:18:23", "火前留名"),
            ("forum-homophone-2013", 870203, 64784, "2013-05-13 05:53:05", "火钳刘明"),
        )
        for label, pid, topic, when, spelling in cases:
            with self.subTest(label=label):
                source_id = "early-src-fire-before-" + label
                self.assertIn(source_id, self.sources)
                source = self.sources[source_id]
                self.assertEqual(
                    source["url"],
                    f"https://www.1point3acres.com/bbs/forum.php?goto=findpost&mod=redirect&pid={pid}&ptid={topic}",
                )
                self.assertEqual((source["source_type"], source["access_level"]), ("primary", "full"))
                self.assertIn(f"发布时间{when}，回帖正文使用“{spelling}”", source["supports"])
                self.assertIn("未标注时区", source["limitations"])
                self.assertEqual(self.refs[source_id]["claims"], ["meaning"])
        earlier_report = self.sources["early-src-fire-before-cntv-2012"]
        self.assertIn("2012年3月2日", earlier_report["supports"])
        self.assertIn("“火前留名”", earlier_report["supports"])
        self.assertNotIn("火钳刘明", earlier_report["supports"])
        self.assertEqual(self.refs[earlier_report["id"]]["claims"], ["meaning"])

    def test_usage_and_adjacent_phrase_are_not_origin_or_aliases(self):
        self.assertEqual(self.entry["aliases"], ["火前留名"])
        self.assertIn("凑热闹式的前排留名", self.entry["meaning"])
        self.assertIn("发弹幕占个位置", self.entry["meaning"])
        self.assertNotIn("山前刘明", self.entry["aliases"])
        report = self.sources["early-src-fire-before-hangzhou-2013"]
        self.assertEqual(report["access_level"], "full")
        self.assertIn("“山前刘明”另释为“删前留名”", report["supports"])
        existing = self.sources["early-src-fire-before"]
        self.assertEqual(existing["access_level"], "full")
        self.assertIn("媒体归因", existing["limitations"])
        self.assertIn("造句是编辑示例", existing["limitations"])
        self.assertEqual(self.refs[existing["id"]]["claims"], ["meaning"])
        media_context = self.entry["origin"]["summary"].rstrip("。").rsplit("。", 1)[0]
        self.assertEqual(
            media_context.rsplit("；", 1)[-1],
            "2014年《深圳晚报》把写法变化归因于输入法",
        )

    def test_dated_w3c_material_does_not_establish_original_bilibili_usage(self):
        source_id = "early-src-fire-before-bilibili-w3c-2019"
        self.assertIn(source_id, self.sources)
        slide = self.sources[source_id]
        self.assertEqual(slide["url"], "https://www.w3.org/2019/03/23-chinese-web-minutes.html#item08")
        self.assertEqual((slide["source_type"], slide["access_level"]), ("primary", "full"))
        self.assertIn("W3C纪要记载2019年3月23日的媒体研讨会", slide["supports"])
        self.assertIn("第3页的弹幕示例图可见完整词形“火钳刘明”", slide["supports"])
        self.assertIn(
            "2019年3月23日是研讨会日期，演示文稿封面文本层含“2016.7”；两者都不是示例图截取或弹幕发送日期",
            slide["limitations"],
        )
        self.assertIn("示例图未标明原播放器、稿件链接、弹幕作者或发送时间", slide["limitations"])
        self.assertEqual(self.refs[source_id]["claims"], ["date"])
        self.assertIn("不是带发送时间的站内记录", self.refs[source_id]["note"])
        demo = self.entry["origin"]["summary"].rstrip("。").rsplit("。", 1)[-1]
        self.assertEqual(
            demo,
            "2019年3月23日W3C研讨会的纪要链接了B站代表的演示文稿；第3页弹幕示例图可见完整词形“火钳刘明”",
        )
        self.assertIn("演示稿封面文本层含“2016.7”；二者都不是示例图的截取或单条弹幕的发送时间", self.entry["notes"])
        self.assertEqual(self.entry["evidence_status"], "partial")
        self.assertEqual(self.entry["origin"]["bilibili_role"], "uncertain")
        self.assertIsNone(self.entry["origin"]["date"])
        data = matrix()
        item = next(q for q in data["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual(data["research_queue"].index(item) + 1, 23)
        self.assertEqual(item["missing_full_claims"], ["origin", "platform_usage"])
        self.assertEqual(item["date_precision"], "unknown")
        for cell in data["cells"]:
            self.assertNotIn(self.entry["id"], cell["date_supported_entry_ids"])

    def test_sources_leave_third_party_rights_with_their_owners(self):
        file = ROOT / "references" / "rights.json"
        registry = json.loads(file.read_text(encoding="utf-8"))
        rights = {r["source_id"]: r for r in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"])
                self.assertFalse(rights[source_id]["relicensed_by_project"])

class FriendsShockedQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-friends-shocked")
        cls.evidence = {row["source_id"]: row for row in cls.entry["evidence"]}

    def test_direct_editorial_use_is_separate_from_the_reported_broadcast(self):
        direct_id = "early-src-friends-shocked-bjnews-2013"
        direct = self.sources[direct_id]
        self.assertEqual(direct["url"], "https://m.bjnews.com.cn/detail/155146595614687.html")
        self.assertEqual((direct["access_level"], direct["source_type"]), ("full", "primary"))
        self.assertIn("2013年7月15日，新京报体育评论员用“我和我的小伙伴们都惊呆了”", direct["supports"])
        self.assertEqual(self.evidence[direct_id]["claims"], ["meaning", "date"])
        report_id = "early-src-friends-shocked-people-2013"
        report = self.sources[report_id]
        self.assertEqual(report["url"], "https://paper.people.com.cn/rmrbhwb/html/2013-08/12/content_1281827.htm")
        self.assertEqual((report["access_level"], report["source_type"]), ("full", "secondary"))
        self.assertIn("并报道6月21日《暴走大事件》第七期多次引用", report["supports"])
        self.assertEqual(self.evidence[report_id]["claims"], ["meaning"])

    def test_annual_list_records_the_short_spelling_and_circulation_only(self):
        source_id = "early-src-friends-shocked-hanyu-2013"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://www.cp.com.cn/Content/2013/12-20/1314310927.html")
        self.assertIn("2013年12月20日“汉语盘点2013”揭晓", source["supports"])
        self.assertIn("列出的词形是“小伙伴们都惊呆了”", source["supports"])
        self.assertEqual(self.evidence[source_id]["claims"], ["date"])

    def test_blog_attribution_and_abbreviation_leave_original_evidence_gaps(self):
        source_id = "early-src-friends-shocked-caixin-2013"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://liuxingliang.blog.caixin.com/archives/65536")
        self.assertIn("将“我伙呆”列为简称", source["supports"])
        self.assertIn("正文也记载“我和小伙伴们都惊呆了”的写法", source["supports"])
        self.assertEqual(source["limitations"], "盘点区分2013年6月的作文截图传播与作者追溯的2011年11月14日作文内容微博发布时间；所述微博原帖待核。")
        self.assertEqual(self.evidence[source_id]["claims"], ["meaning"])
        self.assertEqual(self.entry["aliases"],
                         ["我伙呆", "小伙伴都惊呆了", "小伙伴们都惊呆了", "我和小伙伴们都惊呆了"])
        origin = self.entry["origin"]
        self.assertEqual(
            origin["summary"].split("。"),
            [
                "2013年7月15日《新京报》体育评论直接用了完整词形",
                "8月12日《人民日报海外版》报道流传的端午作文片段及6月21日《暴走大事件》第七期的引用",
                "12月20日，“汉语盘点2013”公布的年度中国媒体十大网络用语收录“小伙伴们都惊呆了”",
                "财新博客的年终盘点称作文截图于2013年6月在微博传播，并将所述作文内容的微博发布时间追溯到2011年11月14日",
                "",
            ],
        )
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        queue = matrix()["research_queue"]
        self.assertEqual(queue[23]["entry_id"], self.entry["id"])
        self.assertEqual(queue[23]["missing_full_claims"], ["origin", "platform_usage"])
        self.assertEqual(queue[23]["status"], "partial")

    def test_each_source_retains_external_rights(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.evidence:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class GeiliQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-geili")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_2010_print_and_dub_nodes_keep_their_media_attribution(self):
        press_id = "early-src-geili-cntv-people-2010"
        press = self.sources[press_id]
        self.assertEqual(press["url"], "https://news.cntv.cn/china/20101110/100611.shtml")
        self.assertIn("2010年11月10日同日转载保留《人民日报》标题", press["supports"])
        self.assertIn("助推文化建设", press["supports"])
        self.assertEqual(self.refs[press_id]["claims"], ["meaning", "date"])
        report_id = "early-src-geili-language-report-2010"
        report = self.sources[report_id]
        self.assertEqual(
            report["url"],
            "https://cernet.edu.cn/zhong_guo_jiao_yu/jiao_yu_bu/fa_bu_hui/fa_bu_hui_xin_xi/201105/t20110513_615244_5.shtml",
        )
        self.assertIn("5月网上传播的《西游记——旅程的终点》中文配音及字幕", report["supports"])
        self.assertIn("南非世界杯期间的扩散", report["supports"])
        self.assertIn("2010年11月10日《人民日报》头版头条用词", report["supports"])
        self.assertIn("中国教育和科研计算机网页面标注2011年5月13日；正文回顾的是2010年的网络传播节点。", report["limitations"])
        self.assertEqual(self.refs[report_id]["claims"], ["date"])

    def test_article_body_contrasts_positive_and_negative_in_game_evaluation(self):
        source_id = "early-src-geili-bili-dnf-2019"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/252869321998892942")
        self.assertEqual((article["source_type"], article["access_level"]), ("primary", "full"))
        self.assertIn("2019年5月13日10:22（cv2674024）", article["supports"])
        self.assertIn(
            "正文首段用“不给力”评价一名玩家的PK表现，用“给力”评价同一玩家的刷图表现。",
            article["supports"],
        )
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])
        platform_sources = [key for key, ref in self.refs.items() if "platform_usage" in ref["claims"]]
        self.assertEqual(platform_sources, [source_id])
        self.assertNotIn("early-src-hiyori-bili", self.refs)
        self.assertIn("early-hiyori-dub", self.entry["relations"])

    def test_public_summary_keeps_year_distinct_from_first_use_and_role(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(
            origin["summary"].split("。"),
            [
                "2010年度语言生活报告记录了2010年5月《西游记——旅程的终点》的中文配音及字幕在网上流传、南非世界杯期间用词扩散；同期配音者采访提到一些用语原先就见于寝室口语",
                "11月10日，《人民日报》在头版标题中用“给力”表示助推建设",
                "2019年的B站游戏专栏用“给力”和“不给力”评议不同玩法的表现",
                "",
            ],
        )
        self.assertIn("出力、助力", self.entry["meaning"])
        self.assertEqual(self.entry["aliases"], ["不给力", "不给力啊老湿"])
        item = matrix()["research_queue"][24]
        self.assertEqual((item["entry_id"], item["status"], item["missing_full_claims"]),
                         ("early-geili", "partial", ["origin"]))

    def test_external_rights_remain_with_the_respective_owners(self):
        rights = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rows = {row["source_id"]: row for row in rights["sources"]}
        for evidence in self.refs:
            with self.subTest(source_id=evidence):
                row = rows[evidence]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class GodSyncQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {row["id"]: row for row in entries}
        cls.entry = cls.by_id["early-god-sync"]
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_dated_2012_forum_and_news_uses_are_not_bilibili_send_times(self):
        forum_id, news_id = "early-src-god-sync-yamibo-2012", "early-src-god-sync-sina-2012"
        forum, news = self.sources[forum_id], self.sources[news_id]
        self.assertEqual(forum["url"], "https://bbs.yamibo.com/thread-169910-1-1.html")
        self.assertEqual(news["url"], "https://ent.sina.com.cn/v/m/2012-12-20/11023816248.shtml?from=wap")
        for source in (forum, news):
            self.assertEqual((source["source_type"], source["access_level"]), ("primary", "full"))
        self.assertEqual(forum["supports"],
                         "主楼页面标为2012年9月2日16:51发布，当前标题包含“神同步”，现有正文链接B站稿件av348943；同日17:31的回帖正文也使用完整词形，评价两部动画片段的搭配。")
        self.assertEqual(forum["limitations"],
                         "两个时刻均取自论坛楼层发布标记。当前标题和正文链接属于论坛页面现文，楼层时间不用于判定标题或链接写入、B站稿件、弹幕或标签的时间。")
        self.assertIn("2012年12月20日的报道正文用“神同步”形容几位演员连续两年在典礼上站位和神情相似", news["supports"])
        for source_id in (forum_id, news_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_platform_claim_is_tied_to_article_body_not_recalled_video_or_metadata(self):
        article_id = "early-src-god-sync-bili-gui-chu"
        article = self.sources[article_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/290717888071173827")
        self.assertEqual((article["source_type"], article["access_level"]), ("primary", "full"))
        self.assertEqual(article["supports"],
                         "B站专栏当前正文以“神同步”评价将成龙素材和《我的滑板鞋》组合的鬼畜作品；页面显示编辑于2019年8月23日15:03（cv3441041）。")
        self.assertEqual(article["limitations"],
                         "核对的是专栏正文及其页面编辑标记，不是所述2015年稿件或相关弹幕的用字、发送或编辑记录。")
        claims = [source_id for source_id, ref in self.refs.items() if "platform_usage" in ref["claims"]]
        self.assertEqual(claims, [article_id])
        self.assertEqual(self.refs[article_id]["claims"], ["meaning", "platform_usage"])
        self.assertNotIn("early-src-synchronization", self.refs)
        self.assertIn("early-src-synchronization",
                      {ref["source_id"] for ref in self.by_id["early-love-circulation"]["evidence"]})

    def test_two_meanings_and_summary_do_not_assign_first_use_or_amplification(self):
        self.assertEqual(self.entry["meaning"],
                         "形容不同的画面、声音、动作或节拍出人意料地吻合。可赞叹混剪中的音画配合，也可调侃生活里恰好相似的动作、站位或表情。")
        self.assertEqual(self.entry["aliases"], ["完美同步"])
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2012年9月2日17:31，百合会一条回帖用“神同步”评价动画片段的搭配；主题主楼标为同日16:51发布，当前标题也含该词，现有正文链接B站稿件av348943",
            "2012年12月20日，新浪娱乐用该词形容连续两年相似的舞台站位与神情",
            "B站专栏cv3441041的当前正文以该词评价鬼畜混剪，页面显示编辑于2019年8月23日",
            "",
        ])
        queue = matrix()["research_queue"]
        item = queue[25]
        self.assertEqual((item["entry_id"], item["status"], item["missing_full_claims"]),
                         ("early-god-sync", "partial", ["origin"]))

    def test_sources_link_out_without_including_third_party_works(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class HighEnergyQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-high-energy")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_exact_spellings_are_dated_to_one_answer_not_another_reply(self):
        source_id = "early-src-high-energy-zhidao-2012"
        answer = self.sources[source_id]
        self.assertEqual(answer["url"], "https://zhidao.baidu.com/question/290298434.html")
        self.assertEqual((answer["source_type"], answer["access_level"]), ("primary", "full"))
        self.assertEqual(answer["supports"],
                         "页面标为2012年3月5日的一条回答在正文并列“前方高能”和“前方高能反应”，解释为在视频爆发性片段播放前发评论提醒或调侃。")
        self.assertEqual(answer["limitations"],
                         "日期属于2012年这条站外回答。2011年7月11日的另一条回答只解释“重点来了”，没有写出完整词形；页面当前问题文字不作2011年用字记录。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.entry["aliases"], ["高能预警", "全程高能", "前方高能反应"])

    def test_spoiler_warning_is_article_text_not_a_timecoded_danmu(self):
        source_id = "early-src-high-energy-bili-detective"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/58872654325357080")
        self.assertEqual((article["source_type"], article["access_level"]), ("primary", "full"))
        self.assertEqual(article["supports"],
                         "《流言侦探》攻略专栏现文以“前方高能”独立成行，下一行提醒即将剧透；页面标注2017年12月6日15:35（cv97007）。")
        self.assertEqual(article["limitations"],
                         "这是站内专栏作者的文字提示，不是视频弹幕；页面日期也不提供这句提示的编辑历史。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])
        self.assertEqual(self.refs["early-src-tencent-danmu"]["claims"], ["meaning", "date"])

    def test_rank_and_reported_count_refer_to_different_danmu(self):
        source_id = "early-src-high-energy-annual18-rank"
        report = self.sources[source_id]
        self.assertEqual(report["url"], "https://tech.sina.com.cn/i/2018-12-27/doc-ihqhqcis0756592.shtml")
        self.assertIn("2018年12月27日的报道记录哔哩哔哩联合中国社会科学院发布年度弹幕榜；“前方高能”按2018年弹幕发送次数排名第二。",
                      report["supports"])
        self.assertIn("年度名次对应2018年站内发送量；47.7065万次是榜首“真实”的发送次数，不是“前方高能”的次数。",
                      report["limitations"])
        self.assertEqual(self.refs[source_id]["claims"], ["date"])
        self.assertEqual(self.refs["mid-src-annual18"]["claims"], ["date"])

    def test_timeline_keeps_dated_media_objects_separate_from_origin(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "百度知道一条标注2012年3月5日的回答，现正文并列“前方高能”和“前方高能反应”，用来说明观众对视频重点片段的提前提示",
            "腾讯ISUX的2018年同步页现文以“前方高能”举例说明弹幕用语，页末记原文发表于2015年10月28日",
            "B站《流言侦探》攻略专栏（页面标注2017年12月6日）以“前方高能”提示即将剧透",
            "2018年12月27日公布的B站年度弹幕榜按当年发送量将“前方高能”列第二",
            "",
        ])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-high-energy", "partial", ["origin"]))

    def test_sources_link_out_without_including_third_party_works(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class KneelQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-kneel")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_forum_examples_distinguish_admiration_and_self_mockery(self):
        examples = [
            ("early-src-kneel-nya-2011", "https://bbs.nyasama.com/archiver/tid-7789.html",
             "论坛的存档页显示2011年10月17日23:35:58的一条回帖用完整词形“给跪了”，前文称赞同人作者创作短篇的效率。",
             "时刻对应含词回帖，不是同页21:09:42的较早回帖、作品发布时刻或论坛首用。"),
            ("early-src-kneel-1p3a-2012", "https://www.1point3acres.com/bbs/thread-28271-1-1.html",
             "2012年3月20日09:44:50的主题帖正文用“给跪了”调侃自己的近况，语境并非赞美别人。",
             "时刻为含词主题帖的页面显示，不是同页09:48:45回帖或发帖账号的注册时间。"),
            ("early-src-kneel-keyfc-guitar-2011", "https://www.keyfc.cc/bbs/showtopic.aspx?page=end&topicid=47735",
             "第4楼现文写“我真的给跪了Orz”，表达对吉他拾音器价格的惊讶；楼层标为2011年9月4日08:10发表，另有同日编辑标记。",
             "两个标记属于同一回帖；现文支持用词和价格语境，发表与编辑标记各有其含义。"),
            ("early-src-kneel-keyfc-danmu-2013", "https://keyfc.cc/bbs/showtopic.aspx?page=end&topicid=52912",
             "第3楼现文写“给弹幕给跪了”，楼层标为2013年4月7日21:43；主楼现有正文链接B站稿件av411792。",
             "用词和时刻属于站外论坛回帖；主楼链接用于识别讨论对象，站内稿件内容、弹幕用词和发送时间应以各自原件为准。"),
        ]
        for source_id, url, fact, limit in examples:
            with self.subTest(source_id=source_id):
                source = self.sources[source_id]
                self.assertEqual((source["url"], source["source_type"], source["access_level"]),
                                 (url, "primary", "full"))
                self.assertEqual((source["supports"], source["limitations"]), (fact, limit))
                self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_han_yu_pan_dian_is_circulation_and_review_is_a_definition(self):
        award_id, review_id = "early-src-kneel-hypd-2012", "early-src-kneel-2012"
        award, review = self.sources[award_id], self.sources[review_id]
        self.assertEqual(award["url"], "https://www.cp.com.cn/Content/2013/11-10/1549175292.html")
        self.assertIn("主办方正文记录2012年12月20日揭晓，“给跪了”入选“2012年度中国媒体十大网络用语”。",
                      award["supports"])
        self.assertEqual(self.refs[award_id]["claims"], ["date"])
        self.assertEqual(review["access_level"], "full")
        self.assertEqual((review["title"], review["url"]),
                         ("2012记忆中的那些流行语", "https://zqb.cyol.com/html/2012-12/20/nw.D110000zgqnb_20121220_3-11.htm"))
        self.assertEqual(review["supports"],
                         "2012年12月20日《中国青年报》第11版桂杰的正文区分用来感叹或叹服与带无奈的自嘲，并将“给跪了”解释为“我给你跪下了”的缩略。")
        self.assertEqual(self.refs[review_id]["claims"], ["meaning", "date"])

    def test_bilibili_use_belongs_to_reader_commentary(self):
        source_id = "early-src-kneel-bili-jashin-2018"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/115332980139751388")
        self.assertEqual((article["source_type"], article["access_level"]), ("primary", "full"))
        self.assertEqual(article["supports"],
                         "B站专栏作者在现正文以“简直给跪了呀”称赞系列构成兼脚本笔安一幸改编过的动画作品；页面标2018年5月7日19:10（cv457230）。")
        self.assertEqual(article["limitations"],
                         "可核内容为专栏作者的当页文字；页面所标时间不用于判定这句话的写入时间，也不作为视频弹幕记录。")
        platform = [key for key, ref in self.refs.items() if "platform_usage" in ref["claims"]]
        self.assertEqual(platform, [source_id])
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])

    def test_partial_chronology_does_not_claim_origin_or_bilibili_amplification(self):
        self.assertEqual(self.entry["aliases"], ["跪了", "献上膝盖"])
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "KeyFansClub论坛一条标为2011年9月4日发表、同日编辑的回帖，现文以“我真的给跪了Orz”表达对价格的惊讶",
            "同年10月17日，喵玉殿论坛回帖用“给跪了”称赞同人短篇作者的创作效率",
            "2012年3月20日，一亩三分地主题帖用该词自嘲近况",
            "2012年12月20日，《中国青年报》第11版区分叹服与无奈自嘲；同日揭晓的“汉语盘点2012”将该词列入年度中国媒体十大网络用语",
            "KeyFansClub论坛一条标为2013年4月7日21:43的回帖现文写“给弹幕给跪了”，主楼现有正文链接B站稿件av411792",
            "B站一篇新番专栏的现正文用“简直给跪了呀”表达叹服，页面标注2018年5月7日19:10",
            "",
        ])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-kneel", "partial", ["origin"]))

    def test_sources_link_out_without_including_third_party_works(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class LifeHardQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {row["id"]: row for row in entries}
        cls.entry = cls.by_id["early-life-hard"]
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_album_and_lyrics_support_the_song_not_a_dated_abbreviation(self):
        label_id, lyric_id = "early-src-life-hard-him-2009", "early-src-life-hard-joox-lyrics"
        label, lyric = self.sources[label_id], self.sources[lyric_id]
        self.assertEqual(label["url"], "https://www.him.com.tw/albumcon.php?cid=41")
        self.assertEqual(lyric["url"], "https://www.joox.com/my-zh_cn/single/oVzTlASwiPO1PR63B64jmQ%3D%3D")
        self.assertEqual(label["supports"],
                         "华研专辑页标注《感官/世界》于2009年10月30日发行，曲目列有林宥嘉演唱的《说谎》，专辑介绍注明词作者施人诚。")
        self.assertEqual(label["limitations"],
                         "该日期是含《说谎》的专辑发行节点，不是四字网络用语的用字或首创记录。")
        for source in (label, lyric):
            self.assertEqual((source["source_type"], source["access_level"]), ("primary", "full"))
        self.assertIn("词作者施人诚、曲作者李双飞", lyric["supports"])
        self.assertEqual(lyric["limitations"],
                         "核对的是歌曲歌词，不是网友把长句写成四字词的帖文；词条仅概述所涉歌词，不收录原文。")
        self.assertEqual(self.refs[label_id]["claims"], ["date"])
        self.assertEqual(self.refs[lyric_id]["claims"], ["meaning"])
        self.assertEqual(self.entry["aliases"], ["人生已经如此艰难"])

    def test_contemporary_reports_map_gloss_and_song_attribution_separately(self):
        length_id, relation_id = "early-src-fire-before-hangzhou-2013", "early-src-life-hard-cqrb-2013"
        gloss, relation = self.sources[length_id], self.sources[relation_id]
        self.assertEqual(gloss["url"], "https://hznews.hangzhou.com.cn/shehui/content/2013-07/05/content_4797567.htm")
        self.assertIn("2013年7月5日张娜的报道把“火钳刘明”解释为看好作品可能走红而在前排留名，并把“山前刘明”另释为“删前留名”。", gloss["supports"])
        self.assertIn("同一篇报道还列出“人艰不拆”，解释为生活已经艰难，有些事不用再戳破。", gloss["supports"])
        fire_ref = next(ref for ref in self.by_id["early-fire-before"]["evidence"] if ref["source_id"] == length_id)
        self.assertEqual(fire_ref["claims"], ["meaning"])
        self.assertEqual(relation["url"], "https://cpc.people.com.cn/n/2013/0807/c87228-22469382.html")
        self.assertEqual(relation["supports"],
                         "人民网2013年8月7日刊载的《重庆日报》报道记录四字词在微博和网站回帖中的用法，并把它的长句释义和林宥嘉《说谎》歌词联系起来。")
        for source_id in (length_id, relation_id):
            self.assertEqual(self.sources[source_id]["access_level"], "full")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_original_review_and_bilibili_record_distinct_authored_uses(self):
        review_id, bili_id = "early-src-life-hard-douban-2013", "early-src-life-hard-bili-2019"
        review, bili = self.sources[review_id], self.sources[bili_id]
        self.assertEqual(review["url"], "https://book.douban.com/review/6210446/")
        self.assertEqual(review["supports"],
                         "页面标注2013年8月12日16:32:07，书评标题和结尾正文都用“人艰不拆”，讨论人际关系中不道破的体谅。")
        self.assertEqual(self.refs[review_id]["claims"], ["meaning", "date"])
        self.assertEqual(bili["url"], "https://www.bilibili.com/opus/277239572025456150")
        self.assertEqual(bili["supports"],
                         "B站作者在专栏当前正文用“人艰不拆”说明遇到他人的难言之隐不必戳破；页面标注2019年7月18日02:31（cv3099460）。")
        self.assertEqual(bili["limitations"],
                         "用词见于专栏作者的现正文。页面时间不代表词句写入或弹幕发送时间，现文不能证明原作台词、站内首用或平台放大。")
        self.assertEqual(self.refs[bili_id]["claims"], ["meaning", "platform_usage"])

    def test_reported_relation_does_not_become_first_post_or_platform_role(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "华研国际音乐标注《感官/世界》于2009年10月30日发行，收录施人诚填词、林宥嘉演唱的《说谎》；歌中有劝人不必拆穿的长句",
            "2013年7月5日，《都市快报》已解释四字词“人艰不拆”；8月7日，人民网刊载的《重庆日报》报道将其与《说谎》歌词联系起来",
            "8月12日，豆瓣书评的标题和正文用这个词谈人际关系",
            "B站专栏cv3099460（页面标注2019年7月18日）现文用它说明不必道破他人的难言之隐",
            "",
        ])
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-life-hard")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-life-hard", "partial", ["origin"]))

    def test_music_and_other_third_party_material_are_not_bundled(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class LittleEducationQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-little-education")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_book_metadata_and_news_do_not_conflate_their_wordings(self):
        book_id, news_id = "early-src-little-education-book-2012", "early-src-little-education-sina-match-2014"
        book, news = self.sources[book_id], self.sources[news_id]
        self.assertEqual(book["url"], "https://read.douban.com/ebook/426992324/")
        self.assertEqual((book["access_level"], book["title"]), ("metadata", "我读书少，你可别骗我（文字版）"))
        self.assertIn("浙江大学出版社和2012年12月，题名包含“可”", book["supports"])
        self.assertEqual(self.refs[book_id]["claims"], ["date"])
        self.assertEqual(news["url"], "https://sports.sina.com.cn/j/2014-10-04/22407359028.shtml")
        self.assertEqual(news["supports"],
                         "2014年10月4日标题写“我读书少你别骗我”；报道正文引述广东广播电视台解说员质疑判罚时写作“我书读得少，你不要骗我”。")
        self.assertEqual(news["limitations"],
                         "短式来自新闻标题，另一写法来自同页所载解说引文；核对的是报道文字，不是赛事音轨。")
        self.assertEqual(self.refs[news_id]["claims"], ["meaning", "date"])

    def test_film_attribution_remains_reported_and_annual_list_is_not_origin(self):
        report_id, annual_id = "early-src-little-education-2014", "early-src-2014-list"
        report = self.sources[report_id]
        self.assertEqual(report["url"], "https://news.12371.cn/2014/12/18/ARTI1418868138687952.shtml")
        self.assertEqual(report["supports"],
                         "共产党员网2014年12月18日转载的《山西日报》报道使用有“可”的“我读书少，你可别骗我”，解释其自嘲、反讽和别欺负老实人的语用，并联系李小龙版《精武门》。")
        self.assertEqual(report["limitations"],
                         "电影联系是当时报道的说法；正文不提供可定位的原片拷贝、音轨或字幕版本，也不证明网络首用。")
        self.assertEqual(self.refs[report_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.refs[annual_id]["claims"], ["date"])

    def test_platform_use_is_an_authored_title_not_an_early_bilibili_comment(self):
        source_id = "early-src-little-education-bili-qin"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/1120551452854452245")
        self.assertEqual((article["source_type"], article["access_level"]), ("primary", "metadata"))
        self.assertEqual(article["supports"],
                         "B站专栏当前标题用省去“你”的“我读书少别骗我”质疑一个历史说法；页面标注2025年10月6日15:51（cv43268277）。")
        self.assertEqual(article["limitations"],
                         "证据是作者当前题名与页面标注时间，不是历史说法本身的依据、弹幕发送记录或标题编辑历史。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])
        self.assertEqual(self.entry["aliases"], [
            "我读书少你不要骗我", "我读书少，你可别骗我", "我书读得少，你不要骗我", "我读书少别骗我",
        ])

    def test_chronology_preserves_separate_dates_and_unresolved_origin(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "豆瓣阅读的书目信息列马伯庸著、浙江大学出版社2012年12月出版的《我读书少，你可别骗我》，书名有“可”字",
            "2014年10月4日，新浪体育用“我读书少你别骗我”作新闻标题，正文引解说员用“我书读得少，你不要骗我”质疑判罚",
            "12月4日，新浪娱乐报道转录网友用短式吐槽新《神雕侠侣》",
            "12月18日，共产党员网转载的《山西日报》报道解释有“可”式的反讽用法，并将说法归于李小龙版《精武门》；Criterion片目仅登记这部1972年影片及演员等资料",
            "12月19日，短式“我读书少，你别骗我”列入“汉语盘点2014”十大网络用语",
            "B站专栏cv43268277页面标注2025年10月6日，当前标题用省去“你”的写法表达质疑",
            "",
        ])
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-little-education")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-little-education", "partial", ["origin", "platform_usage"]))

    def test_sources_link_out_and_do_not_include_book_or_clips(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class OrzQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-orz")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_dated_log_and_chinese_press_describe_distinct_attestations(self):
        jp_id, hk_id = "early-src-orz-hatena-2004", "early-src-orz-sun-2007"
        blog, press = self.sources[jp_id], self.sources[hk_id]
        self.assertEqual(blog["url"], "https://suikyo.hatenadiary.org/entry/20041230/p1")
        self.assertEqual(blog["supports"],
                         "2004年12月30日的日文个人日志标题直接写小写“orz”，正文提及名称“失意体前屈”。")
        self.assertEqual(blog["limitations"],
                         "日志以疑问谈及台湾，日期和文字属于作者所写的日志；标题本身不证明台湾网帖首用或跨站传播顺序。")
        self.assertEqual(press["url"], "https://the-sun.on.cc/channels/news/20070412/20070412021515_0000.html")
        self.assertIn("区分失意、佩服等用法，并列出“Otz”“OTL”等写法", press["supports"])
        self.assertEqual(self.sources["early-src-orz"]["access_level"], "full")
        self.assertEqual(self.refs[jp_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.refs[hk_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.entry["aliases"], ["orz", "OTZ", "囧rz", "OTL"])

    def test_positive_song_and_exam_contexts_do_not_establish_normal_frequency(self):
        song_id, exam_id = "early-src-orz-mayday-2005", "early-src-orz-ceec-2006"
        song, exam = self.sources[song_id], self.sources[exam_id]
        self.assertEqual(song["url"], "https://www.joox.com/my-zh_cn/single/r06dbmRggr5QlTzGRWppWg%3D%3D")
        self.assertEqual(song["supports"],
                         "五月天歌曲《恋爱ing》的歌词页标注2005年8月26日；歌词以分开的“O R Z”表达感激。")
        self.assertEqual(exam["url"], "https://www.ceec.edu.tw/files/file_pool/1/0j076791832458497114/95chinese.pdf")
        self.assertEqual(exam["supports"],
                         "2006年（95学年度）国文学测试卷PDF第7页（试卷印刷页码第6页）非选择题第一题把“3Q得 Orz”作为语文改写示例，对应的是用五体投地表示感谢。")
        self.assertEqual(exam["limitations"],
                         "这是命题题干中的改写示例，不是要求考生自行解读未解释的符号，也不代表日常解释或用法频率。")
        self.assertIn("PDF第7页（印刷页码第6页）", self.refs[exam_id]["note"])
        for source_id in (song_id, exam_id):
            self.assertEqual(self.sources[source_id]["access_level"], "full")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_bilibili_use_is_attributed_to_article_author(self):
        source_id = "early-src-orz-bili-analysis-2018"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/182498786815298188")
        self.assertEqual(article["supports"],
                         "B站专栏作者在当前正文中用“ORZ”自嘲对节目中的推理还没理顺；页面标注2018年11月4日19:08（cv1455501）。")
        self.assertEqual(article["limitations"],
                         "这是作者现文的句尾符号，不是综艺台词、视频弹幕或可由页面日期定年的编辑记录。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])

    def test_history_does_not_promote_prehistory_to_first_use(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2004年12月30日，一则日文日志用“orz”作标题并提到“失意体前屈”",
            "五月天《恋爱ing》的歌曲页面标注2005年8月26日，歌词将分写的“O R Z”用于感谢；2006年台湾95学年度学测国文试卷把带“Orz”的致谢写法用作改写示例",
            "2007年香港《太阳报》记录失意和佩服等语义，2008年新浪教育记录“囧rz”变体",
            "B站专栏cv1455501（页面标注2018年11月4日）的当前正文以“ORZ”自嘲没理顺推理",
            "",
        ])
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-orz")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-orz", "partial", ["origin"]))

    def test_song_exam_and_other_third_party_sources_remain_link_only(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class RanbingluanQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(row for row in entries if row["id"] == "early-ranbingluan")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_long_phrase_and_shortened_title_keep_separate_dated_objects(self):
        weekly_id, title_id = "early-src-ranbingluan-dnf-week01", "early-src-ranbingluan-leiphone-2015"
        weekly, title = self.sources[weekly_id], self.sources[title_id]
        self.assertEqual(weekly["url"], "https://dnf.17173.com/dcc/week/001.shtml")
        self.assertEqual(weekly["supports"],
                         "第001期的当前结语在庆祝周刊写完后用完整的“然而并没有什么卵用”自嘲；页面末尾预告下期于2015年5月15日更新。")
        self.assertEqual(weekly["limitations"],
                         "5月15日是下期更新预告，不是本期或长句出现的明确发布日期；结语的写法是长句而非“然并卵”。")
        self.assertEqual(self.refs[weekly_id]["claims"], ["meaning"])
        self.assertEqual(title["url"], "https://www.leiphone.com/category/zhuanlan/E0yVSwYziGrcpJSZ.html")
        self.assertIn("2015年6月10日16:13的文章标题用“然并卵”", title["supports"])
        self.assertEqual(self.refs[title_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.entry["aliases"], ["然而并没有什么卵用"])

    def test_press_attribution_and_interview_are_not_origin_evidence(self):
        usage_id, award_id = "early-src-ranbingluan-paper-usage-2015", "early-src-ranbingluan-paper-award-2015"
        usage, award = self.sources[usage_id], self.sources[award_id]
        self.assertEqual(usage["url"], "https://m.thepaper.cn/newsDetail_forward_1348724")
        self.assertEqual(usage["supports"],
                         "2015年7月5日罗昕整理稿将“然并卵”解释为“然而并没有什么卵用”的缩略，说明无奈、调侃语气，并把传播联系到王老菊的游戏解说和《暴走大事件》张全蛋片段。")
        self.assertEqual(usage["limitations"],
                         "游戏解说和节目联系是文章的归因；文中未提供含词的原视频具体时间、首个缩写者或可定位的首次发送记录。")
        self.assertEqual(award["url"], "https://m.thepaper.cn/newsDetail_forward_1409138")
        self.assertEqual(award["supports"],
                         "2015年12月15日同期记者采访《咬文嚼字》执行主编，报道该词因粗俗有争议被剔除，并列出不含该词的最终十条。")
        self.assertEqual(self.refs[usage_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.refs[award_id]["claims"], ["date"])
        self.assertEqual(self.refs["early-src-2015-list"]["claims"], ["date"])

    def test_bilibili_cycling_article_is_not_dated_by_trip_or_danmu(self):
        source_id = "early-src-ranbingluan-bili-cycling"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/682296524876546071")
        self.assertEqual(article["supports"],
                         "B站骑行专栏当前正文用“然并卵”吐槽下坡后仍未到预想地点；页面标注2022年7月13日15:38（cv17548777）。")
        self.assertEqual(article["limitations"],
                         "这是站内作者专栏正文的用词；2019是题名所述骑行时间，不是文章用字日期，也不是视频弹幕记录。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])

    def test_chronology_keeps_circulation_but_leaves_first_use_open(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "17173《一周一报》第001期现文用长句自嘲，页末的2015年5月15日是下期更新预告",
            "2015年6月10日，雷峰网用短式“然并卵”在标题中讨论一项服务的实际作用",
            "7月5日，澎湃新闻解释长短式关系，并把传播联系到游戏解说和《暴走大事件》",
            "12月15日，《咬文嚼字》公布年度十大流行语，执行主编在同期采访中说该词因粗俗有争议被剔除",
            "B站专栏cv17548777页面标注2022年7月13日，现正文以短式吐槽骑行结果不及预期",
            "",
        ])
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-ranbingluan")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-ranbingluan", "partial", ["origin"]))

    def test_rights_keep_publisher_works_external(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class SayThreeTimesQueueEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {row["id"]: row for row in entries}
        cls.entry = cls.by_id["early-say-three-times"]
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_dated_pages_and_current_forms_are_separate_from_reported_search_spike(self):
        blog_id, notice_id = "early-src-say-three-sina-nba-2015", "early-src-say-three-robomaster-2015"
        blog, notice = self.sources[blog_id], self.sources[notice_id]
        self.assertEqual((blog["access_level"], notice["access_level"]), ("full", "full"))
        self.assertEqual(blog["url"], "https://blog.sina.com.cn/s/blog_5c4bb2910102wd3z.html")
        self.assertEqual(blog["supports"],
                         "标注2015年6月15日11:47:32的体育博文，在连写三次相同的赞叹后，用完整的“重要的事情说三遍”说明为何重复。")
        self.assertEqual(notice["url"], "https://bbs.robomaster.com/article/878")
        self.assertEqual(notice["supports"],
                         "RoboMaster社区公告页标注2015年6月16日，当前正文写短式“重要的事说三遍”，并把提醒填写邮件主题的句子实际重复三次。")
        self.assertEqual(notice["limitations"],
                         "日期为公告页面标注，不是该行文字的版本时间；现文另有暂停申请说明。")
        for source_id in (blog_id, notice_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])
        research_id = "early-src-say-three-ccnu-search-2015"
        research = self.sources[research_id]
        self.assertEqual(research["url"], "https://nlp.ccnu.edu.cn/news/59")
        self.assertEqual(research["supports"],
                         "2017年12月27日发布的整理页回顾2015年6月21日出现搜索量增长，并把房地产电台广告作为可能的流行来源之一。")
        self.assertEqual(self.refs[research_id]["claims"], ["date"])

    def test_independent_award_lists_have_no_conflicting_membership(self):
        omitted_id = "early-src-say-three-people-award-2015"
        included_id = "early-src-city-play-chinese-review-2015"
        omitted, included = self.sources[omitted_id], self.sources[included_id]
        self.assertEqual(omitted["url"], "https://paper.people.com.cn/rmrbhwb/html/2015-12/26/content_1643318.htm")
        self.assertEqual(omitted["supports"],
                         "《人民日报海外版》2015年12月26日第05版刊载的评论记载，12月15日公布的《咬文嚼字》十大流行语没有收入“重要的事说三遍”，文中给出的理由是最初来源不清。")
        self.assertEqual(included["url"], "https://www.cp.com.cn/Content/2015/12-22/0011465912.html")
        self.assertIn("会上公布的2015年度十大网络用语正式收录“你们城里人真会玩”。", included["supports"])
        self.assertIn("同一份名单也正式收录“重要的事情说三遍”。", included["supports"])
        city_ref = next(ref for ref in self.by_id["early-city-play"]["evidence"] if ref["source_id"] == included_id)
        self.assertEqual(city_ref["claims"], ["origin"])
        for source_id in (omitted_id, included_id, "early-src-2015-list"):
            self.assertEqual(self.refs[source_id]["claims"], ["date"])

    def test_platform_claim_is_drawing_article_body(self):
        source_id = "early-src-say-three-bili-drawing-2017"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/read/cv9307/")
        self.assertEqual(article["supports"],
                         "B站绘画教程当前正文把减弱结构的建议重复三次，随后写“重要的事情说三遍”；专栏页标注2017年9月7日（cv9307）。")
        self.assertEqual(article["limitations"],
                         "词句属于专栏教程正文，不是标题所提视频音轨、弹幕或这句文本的编辑历史。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])
        self.assertEqual(self.entry["aliases"], ["重要的事说三遍"])

    def test_timeline_does_not_claim_an_origin_or_adoption_route(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2015年6月15日，王猛体育博文在连写三次赞叹后使用全式；RoboMaster公告（页面标注6月16日）现文用短式并重复提醒三次",
            "华中师范大学网络媒体中心其后的整理页报告6月21日搜索量增长，并提及房地产广告的可能联系",
            "12月15日《咬文嚼字》榜单未收录；同期报道记载，评选未查到该表达的来源；12月21日“汉语盘点2015”的2015年度十大网络用语正式收录全式",
            "B站绘画教程cv9307（页面标注2017年9月7日）现文以这句话强调一项绘画要点",
            "",
        ])
        self.assertEqual(self.entry["notes"].split("。"), [
            "2015年留下书面使用、搜索增长与年度评选记录",
            "作为可能线索的房地产电台广告尚无可核原音频或首播时间；现有站内用例是专栏正文",
            "",
        ])
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-say-three-times")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"]),
                         ("early-say-three-times", "partial", ["origin"]))

    def test_rights_still_keep_publisher_material_external(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class SeriousLoseEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-serious-lose")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_early_attestations_distinguish_forum_panel_and_blog(self):
        panel_id, blog_id = "early-src-serious-lose-ptt-panel-2009", "early-src-serious-lose-blog-2009"
        panel, blog = self.sources[panel_id], self.sources[blog_id]
        forum_id = "early-src-serious-lose-2cha-2007"
        self.assertEqual((self.sources[forum_id]["url"], self.refs[forum_id]["claims"]),
                         ("https://2cha.org/f7b/read.php?key=1171360562&ls=50", ["meaning", "date"]))
        self.assertEqual(self.sources[forum_id]["supports"],
                         "主题串第34楼现文用完整繁体“認真你就輸了”回应争论，页面标注2007年3月6日15:36；同日第28至30楼使用短式“認真就輸了”。")
        self.assertEqual(self.sources[forum_id]["limitations"], "只取现存楼层文字和页面所标时间；页面未标时区，也不记载最初造句或跨站流转。")
        self.assertEqual((panel["url"], self.refs[panel_id]["claims"]),
                         ("https://ir.lib.nycu.edu.tw/bitstream/11536/123553/1/200905102112.pdf#page=6", ["date"]))
        self.assertEqual(panel["supports"],
                         "2009年3月5日政大座谈纪实的PDF第6页记录，发言者在谈论批踢踢实业坊（PTT）讨论风气时，举了辩解者被回以“你認真你就輸了”的情形。")
        self.assertEqual(panel["limitations"], "日期是座谈日期；这段是发言者举例，不是原PTT贴文或回帖，也不指明措辞的首用。")
        self.assertEqual((blog["url"], self.refs[blog_id]["claims"]),
                         ("https://gazing-eyes.blogspot.com/2009/11/blog-post_08.html?m=0", ["meaning", "date"]))
        self.assertEqual(blog["supports"],
                         "原博文页面标注2009年11月8日，正文直接使用“認真你就輸了”，既谈到用它提醒别人别太在意网络言论，也批评有人借它嘲笑认真回应者。")

    def test_acfun_current_branding_and_retrospective_account_have_distinct_scope(self):
        official_id, talk_id = "early-src-serious-lose-acfun-intro", "early-src-serious-lose-acfun-talk-2017"
        official, talk = self.sources[official_id], self.sources[talk_id]
        self.assertEqual((official["url"], self.refs[official_id]["claims"]), ("https://www.acfun.cn/info/", ["meaning"]))
        self.assertEqual(official["supports"],
                         "AcFun现行简介分别写明网站于2007年6月6日成立、自述从创立之初以“认真你就输了”为文化导向；页面标题用变体“认真你就输啦”。")
        self.assertEqual(official["limitations"], "成立日期和文化导向均为现行简介的回述；页面没有给出当年首次挂出口号的站标或措辞的来源。")
        self.assertEqual((talk["url"], self.refs[talk_id]["claims"]),
                         ("https://www.tmtpost.com/2577396.html", ["meaning", "date"]))
        self.assertEqual(talk["supports"],
                         "钛媒体2017年3月6日刊出的分享节选中，AcFun内容中心总经理冯舒婷说，站方把在A站早已流行的“认真你就输了”用作口号。")
        self.assertEqual(talk["limitations"],
                         "核对的是钛媒体刊出的节选正文；这是发言者对口号采用的说明，不是早期站标原件、首次造词记录或对B站传播路径的记载。")
        tencent = self.refs["early-src-tencent-danmu"]
        self.assertEqual(tencent["claims"], ["meaning"])
        self.assertEqual(tencent["note"],
                         "2018年6月29日的同步页正文把它引为AcFun口号；2015年10月28日是页末为文章标注的原始发表时间。")
        self.assertEqual(self.entry["aliases"], ["认真就输了", "认真你就输啦"])

    def test_bilibili_example_is_current_column_prose(self):
        source_id = "early-src-serious-lose-bili-jinyiwei-2018"
        article = self.sources[source_id]
        self.assertEqual(article["url"], "https://www.bilibili.com/opus/146763683956725688")
        self.assertEqual(article["supports"],
                         "标注2018年7月31日的B站专栏cv840069，当前正文用“认真你就输了”打趣并转入对影视作品中常见锦衣卫形象的区分。")
        self.assertEqual(article["limitations"], "核对的是作者专栏现文与页面日期，不是视频对白、弹幕发送记录或文本编辑记录。")
        later = [
            ("early-src-serious-lose-bili-webfiction-2019", "https://www.bilibili.com/opus/251232913685639330",
             "B站专栏页面标注2019年5月9日00:32；作者现文用“认真你就输了”劝读者别把营销号和某些网文的内容当真。"),
            ("early-src-serious-lose-bili-comments-2020", "https://www.bilibili.com/opus/367307664744048419",
             "B站专栏页面标注2020年3月16日19:41；作者在讨论评论区复制和博赞现象时，用“认真你就输了”概括并批评部分人把这类做法当成玩笑的说法。"),
        ]
        for sid, url, supports in later:
            self.assertEqual((self.sources[sid]["url"], self.sources[sid]["supports"]), (url, supports))
            self.assertEqual(self.sources[sid]["limitations"], "所引词句见于作者现正文，页面时间不等于该词句的写入或编辑时间，不是评论或弹幕的原始发送记录。")
            self.assertEqual(self.refs[sid]["claims"], ["meaning", "platform_usage"])
        self.assertEqual([ref["source_id"] for ref in self.refs.values() if "platform_usage" in ref["claims"]],
                         [source_id, *(sid for sid, _, _ in later)])

    def test_early_circulation_is_not_first_use_or_import_route(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2cha存留主题串的第34楼用完整繁体“認真你就輸了”回应争论，页面标注2007年3月6日；同日第28至30楼用短式“認真就輸了”",
            "2009年3月5日政大座谈纪实引用较长形式“你认真你就输了”，同年11月8日博文《修羅場》直接使用完整短句",
            "2017年钛媒体刊出的分享节选记载，AcFun内容中心总经理将口号的采用归于它先在站内流行；腾讯ISUX的2018年同步页把它引为AcFun口号，页末标明文章原始发表于2015年10月28日",
            "AcFun现行简介记载网站于2007年6月6日成立，并回述从创立之初以该句为文化导向",
            "标注2018年7月31日的B站专栏现文用该句打趣影视形象；另一篇标注2019年5月9日的专栏现文用它劝读者别把营销号和某些网文当真；标注2020年3月16日的专栏作者在现文中借它转述并批评把评论区博赞当成玩笑的说法",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "2007年论坛楼层和2009年座谈、博客是站外用例；AcFun现行简介与职员的回述记录站方采用口号的说法。B站用例来自专栏作者现文，最初造句、站标首次启用日期及传入B站的路径仍待考。")
        row = next(row for row in matrix()["research_queue"] if row["entry_id"] == "early-serious-lose")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-serious-lose", "partial", ["origin"], "unknown"))

    def test_source_depth_and_external_rights(self):
        rights = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        by_source = {record["source_id"]: record for record in rights["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                record = by_source[source_id]
                self.assertEqual(record["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(record["bundled_full_work"] or record["relicensed_by_project"])

class SiteTreasureEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry["id"]: entry for entry in entries}
        cls.entry = cls.by_id["early-site-treasure"]
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_press_covers_two_distinct_senses_without_setting_an_award(self):
        qd_id, whb_id = "early-src-site-treasure-qdaily-2016", "early-src-site-treasure-whb-2017"
        qd, whb = self.sources[qd_id], self.sources[whb_id]
        self.assertEqual(qd["url"], "https://www.sohu.com/a/60421111_375361")
        self.assertEqual(qd["supports"],
                         "页面标注2016年2月25日的转载正文以“镇站之宝”形容B站没有广告这一特色，所指并非一条视频。")
        self.assertEqual(qd["limitations"], "日期是这一转载页的标注；此条用例只证明作者这样用词，不用来判断平台广告政策，也不证明措辞首用。")
        self.assertEqual(whb["url"], "https://dzb.whb.cn/images/2017-02/23/9/90223.pdf#page=1")
        self.assertEqual(whb["supports"],
                         "《文汇报》2017年2月23日第9版报道把历史正剧二创称为弹幕网站的“镇站之宝”，举到将历史剧台词改编为说唱的作品。")
        self.assertEqual(whb["limitations"], "报道描述一类二创的口碑，不是平台发布的获奖名单，也没有给出这一称呼的首用记录。")
        for source_id in (qd_id, whb_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_bilibili_prose_and_quoted_comment_have_distinct_scope(self):
        column_id, quotation_id = "early-src-site-treasure-bili-danmu-2017", "early-src-site-treasure-bili-green-2021"
        column, quotation = self.sources[column_id], self.sources[quotation_id]
        self.assertEqual(column["url"], "https://www.bilibili.com/opus/39520287604316374")
        self.assertEqual(column["supports"],
                         "标注2017年10月15日的哔哩哔哩专栏cv35230，在第三类“契合视频型”的现文中把几件弹幕作品称为“镇站之宝”，并说它们受到不同程度的破坏。")
        self.assertEqual(column["limitations"], "采的是专栏中的现存文字，不是视频弹幕原记录、逐字修订日期或平台对弹幕规则的正式说明。")
        self.assertEqual(quotation["url"], "https://www.bilibili.com/opus/593571081674055268")
        self.assertEqual(quotation["supports"],
                         "标注2021年11月16日的B站专栏转引一则称《〖穿越〗绿光》为“镇站之宝”的评论，文章将该评论写为2017年留言。")
        self.assertEqual(quotation["limitations"], "看到的是2021年页面中的转引，不是2017年原评论、原时间戳或视频本身的弹幕，也不是该视频获授称号的记录。")
        self.assertEqual(self.refs[column_id]["claims"], ["meaning", "platform_usage"])
        self.assertEqual(self.refs[quotation_id]["claims"], ["meaning"])
        self.assertEqual([ref["source_id"] for ref in self.refs.values() if "platform_usage" in ref["claims"]], [column_id])

    def test_acfun_title_and_bilibili_retrospective_are_not_origin_records(self):
        acfun_id, badapple_id = "early-src-site-treasure-acfun-2020", "early-src-badapple-history"
        acfun = self.sources[acfun_id]
        self.assertEqual(acfun["url"], "https://m.acfun.cn/v/?ac=17520309")
        self.assertEqual(acfun["supports"],
                         "AcFun稿件ac17520309页面标注2020年8月21日，当前标题用“最后镇站之宝？”为同人视频作问句式推荐。")
        self.assertEqual(acfun["limitations"], "所采为稿件当前题名和页面日期；页面日期不能确定标题写入时间，题名是作者的问句。")
        self.assertEqual(self.refs[badapple_id]["note"],
                         "回顾文章以此称赞《Bad Apple!!》的经典地位；标题中的2009年不是可核的首称日期。")
        self.assertNotIn("early-src-popular-history", self.refs)
        self.assertIn(badapple_id, {ref["source_id"] for ref in self.by_id["early-bad-apple"]["evidence"]})
        for source_id in (acfun_id, badapple_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning"])

    def test_timeline_keeps_first_use_unknown_and_preserves_index_links(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "页面标注2016年2月25日的《好奇心日报》转载稿以“镇站之宝”形容B站没有广告这一特色",
            "2017年2月23日《文汇报》报道以该称谓讨论历史正剧二创；页面标注10月15日的B站专栏cv35230现文用它称赞经典弹幕作品",
            "页面标注2020年8月21日的一篇AcFun稿件现标题也用该词作推荐",
            "2021年B站专栏转引一条称《〖穿越〗绿光》为“镇站之宝”的留言，文章称该留言来自2017年",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "已见的用例涵盖B站经典弹幕作品、网站特色和AcFun稿件。作品的上线时间与称谓出现的时间是两个记录；早期首次用词及具体作品最初获称的时间仍待考。")
        self.assertEqual((self.entry["aliases"], self.entry["relations"]),
                         (["镇站神作"], ["early-bad-apple", "early-kuroko"]))
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-site-treasure")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-site-treasure", "partial", ["origin"], "unknown"))

    def test_new_sources_keep_text_and_media_external(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {item["source_id"]: item for item in registry["sources"]}
        self.assertNotIn("early-src-popular-history", self.sources)
        self.assertNotIn("early-src-popular-history", rights)
        self.assertIn("early-src-badapple-history", rights)
        for source_id in (key for key in self.refs if key.startswith("early-src-site-treasure-")):
            with self.subTest(source_id=source_id):
                expected_access = "metadata" if source_id.endswith("acfun-2020") else "full"
                self.assertEqual(self.sources[source_id]["access_level"], expected_access)
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class SourceOfAllEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.by_id = {entry["id"]: entry for entry in entries}
        cls.entry = cls.by_id["early-source-of-all"]
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_ordinary_phrase_and_historical_tag_sample_are_distinct(self):
        ntl_id, theb_id = "early-src-source-of-all-ntl-2007", "early-src-source-of-all-theb-2015"
        ntl, theb = self.sources[ntl_id], self.sources[theb_id]
        self.assertEqual((ntl["url"], self.refs[ntl_id]["claims"]),
                         ("https://www.ntl.edu.tw/public/Attachment/992882846.pdf#page=5", ["meaning"]))
        self.assertEqual(ntl["supports"],
                         "2007年10月第3卷第4期中，李少萍的文章用“萬惡之源”把贫穷描述为相关社会问题的根由，属于普通书面用法。")
        self.assertEqual((theb["url"], self.refs[theb_id]["claims"]), ("https://chl.la/theb-2.pdf#page=4", ["date", "platform_usage"]))
        self.assertEqual(theb["supports"],
                         "封面标注2015年9月16日的第二版报告，第4页展示作者当时整理的B站视频标签数据，示例截图的首行有“万恶之源”。")
        self.assertEqual(theb["limitations"],
                         "证据是报告中的标签样本截图；该行没有独立的视频记录和标注时间，报告日期不能当作标签添加时间，也不能确定是哪个视频、谁加的标签。")

    def test_direct_platform_sources_cover_two_uses_without_proving_first_upload(self):
        guichu_id = "early-src-source-of-all-bili-guichu-2019"
        dame_id = "early-src-source-of-all-bili-damedane-2020"
        guichu, dame = self.sources[guichu_id], self.sources[dame_id]
        self.assertEqual(guichu["url"], "https://www.bilibili.com/opus/289781791353930208")
        self.assertEqual(guichu["supports"],
                         "标注2019年8月20日的B站专栏cv3409334当前标题和正文都出现“万恶之源”，作者用它引出《最终鬼畜蓝蓝路》（av106）。")
        self.assertEqual(guichu["limitations"],
                         "核对的是专栏现文的用法；不核实它列出的素材首发时间，也不把标题中的等号作为“万恶之源”和“镇站之宝”通用关系。")
        self.assertEqual(dame["url"], "https://www.bilibili.com/opus/423745484928193776")
        self.assertEqual(dame["supports"],
                         "标注2020年8月15日的B站专栏cv7186102在现文中先举《如龙0》里的歌曲为素材，再把引发后续模仿的另一个视频称为“万恶之源”。")
        self.assertEqual(dame["limitations"],
                         "登记的是专栏作者对两个节点的区别和用词，不验证文章所述视频首发日期、播放量或这句话的首次落笔时间。")
        self.assertEqual([ref["source_id"] for ref in self.refs.values() if "platform_usage" in ref["claims"]],
                         ["early-src-source-of-all-theb-2015", guichu_id, dame_id])

    def test_later_recalls_and_indirect_old_video_do_not_date_phrase(self):
        self.assertNotIn("early-src-geping-source", self.refs)
        self.assertIn("early-src-geping-source", {
            ref["source_id"] for ref in self.by_id["early-geping"]["evidence"]})
        for source_id in ("early-src-guichu-history", "early-src-all-source-caijing"):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning"])

    def test_timeline_keeps_first_use_and_platform_role_open(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2007年10月《臺灣圖書館管理季刊》已有把它用于描述社会问题根由的普通书面用法",
            "陈昊亮《TheB》第二版（封面标注2015年9月16日）的B站视频标签样本里有“万恶之源”",
            "标注2019年8月20日的B站专栏cv3409334现文用它引出《最终鬼畜蓝蓝路》（av106）；2020年另一篇B站专栏以《如龙0》歌曲为素材例，把后续引发模仿的视频称为“万恶之源”",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "早期标签样本、专栏用语和媒体回顾记录了不同场景。个别原素材的拍摄或上线日期不是该词的首用日期；最早何时用于二创、标签何时添加仍待考。")
        self.assertEqual(self.entry["aliases"], ["一切的开始"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-source-of-all")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-source-of-all", "partial", ["origin"], "unknown"))

    def test_newly_cited_sources_are_full_readings_and_contents_remain_external(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {item["source_id"]: item for item in registry["sources"]}
        for source_id in (key for key in self.refs if key.startswith("early-src-source-of-all-")):
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                row = rights[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class TooBeautifulEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-too-beautiful")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_album_release_is_separate_from_track_page_and_lyric_wording(self):
        album_id, lyrics_id = "early-src-too-beautiful-sony-album-2003", "early-src-too-beautiful-joox-lyrics"
        album, lyrics = self.sources[album_id], self.sources[lyrics_id]
        self.assertEqual(album["url"], "https://music.sonyselect.net/page/album.html?id=20208")
        self.assertEqual(album["supports"], "索尼的专辑介绍记载《看我72变》于2003年3月7日发行，曲目表第5首为《布拉格广场》。")
        self.assertEqual(album["limitations"], "2003年3月7日是专辑说明所列发行日；页面另标2025年1月14日。曲目表不用于核对歌词，两处日期也不对应网络反讽用法。")
        self.assertEqual((lyrics["url"], self.refs[lyrics_id]["claims"]),
                         ("https://www.joox.com/mo/single/47QsHELWJXrPTKHUiPKC0Q==", ["meaning"]))
        self.assertEqual(lyrics["supports"], "JOOX歌曲页列方文山作词、周杰伦作曲，歌词里以“那”起句的相关表达用于赞叹广场暮景。")
        self.assertEqual(lyrics["limitations"],
                         "核对歌词和署名，只概述对应场景；本页曲目标注2003年3月6日，不能代替索尼所列专辑发行日，也不用于判定反讽首用。")

    def test_reported_reaction_and_authors_usage_have_distinct_dates(self):
        photos_id, doraemon_id = "early-src-too-beautiful-sina-photo-2014", "early-src-too-beautiful-sina-doraemon-2014"
        photos, doraemon = self.sources[photos_id], self.sources[doraemon_id]
        self.assertEqual(photos["url"], "https://ent.sina.com.cn/z/v/2014-05-28/11434149440.shtml")
        self.assertEqual(photos["supports"], "2014年5月28日报道在提到一组越南版《还珠格格》定妆照时，转述网友用以“那”起句的版本吐槽照片。")
        self.assertEqual(photos["limitations"], "日期是报道日；未提供所引评论的原帖或发布时间，报道不能证明这套照片是反讽语用的起点。")
        self.assertEqual(doraemon["url"], "https://games.sina.com.cn/j/n/2014-07-03/1143796175.shtml")
        self.assertEqual(doraemon["title"], "越南人民真人版《哆啦A梦》无情毁童年")
        self.assertEqual(doraemon["limitations"], "记录的是文章自己的用例，不是影片对白、公开视频评论或反讽语用的首次记录。")
        self.assertEqual(doraemon["supports"], "2014年7月3日的新浪游戏文章在描述真人版《哆啦A梦》造型时，作者在正文直接用以“这”起句的版本表达错愕和调侃。")
        for source_id in (photos_id, doraemon_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_contemporaneous_attribution_award_form_and_platform_variant(self):
        cnr_id, list_id = "early-src-too-beautiful-cnr-2014", "early-src-2014-list"
        bili_id = "early-src-too-beautiful-bili-variant-2020"
        cnr, bili = self.sources[cnr_id], self.sources[bili_id]
        self.assertEqual(cnr["url"], "https://finance.cnr.cn/2014jingji/txgs/20141206/t20141206_517008175.shtml")
        self.assertEqual(cnr["supports"],
                         "央广网2014年12月6日盘点把以“这”起句的流行写法与歌曲《布拉格广场》相联系，并解释其用好听的话反说画面令人错愕的语用。")
        self.assertEqual(cnr["limitations"], "这是同期对词形联系和语用的报道；文章写的是流行写法，不用于准确转写歌词或判定谁先改作反话。")
        self.assertEqual(self.refs[cnr_id]["claims"], ["meaning"])
        self.assertEqual(self.sources[list_id]["url"], "https://www.cp.com.cn/Content/2014/12-19/1719339365.html")
        self.assertEqual(self.refs[list_id]["claims"], ["date"])
        self.assertEqual(self.refs[list_id]["note"], "主办方2014年12月19日公布的年度十大网络用语采用不带指示词的形式。")
        self.assertEqual(bili["url"], "https://www.bilibili.com/opus/371758058316043387")
        self.assertEqual(bili["supports"], "标注2020年3月28日的B站攻略cv5332943，现文谈玩家对战速度不足时用“画面太美我不敢描述”调侃。")
        self.assertEqual(bili["limitations"], "它把“不敢看”改成“不敢描述”，只说明相近句式的用法；不是完整梗名或弹幕发送日期的记录。")
        self.assertEqual(self.refs[bili_id]["claims"], ["meaning"])

    def test_circulation_year_is_not_coinage_and_exact_platform_example_is_open(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "索尼记载2003年3月7日发行的《看我72变》收录《布拉格广场》；JOOX所示歌词相关句以“那”起句，描写广场暮景",
            "2014年5月28日新浪娱乐转述网友用这一句式吐槽越南版《还珠格格》定妆照，7月3日新浪游戏文章则直接用以“这”起句的形式调侃真人版《哆啦A梦》",
            "12月6日央广网把网络反讽用法与该歌曲联系起来；12月19日“汉语盘点2014”的年度十大网络用语收录不带指示词的形式",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "2014年有媒体转引、作者直接使用和年度入选三类记录。反讽用法的第一条网络原帖、B站同一词形的早期原始记录仍待考；这里的B站攻略是改写句式。")
        self.assertEqual(self.entry["aliases"], ["这画面太美", "画美不看"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-too-beautiful")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-too-beautiful", "partial", ["origin", "platform_usage"], "unknown"))

    def test_sources_are_locators_not_republished_lyrics_or_visuals(self):
        rights = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        by_source = {item["source_id"]: item for item in rights["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                row = by_source[source_id]
                self.assertEqual(row["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(row["bundled_full_work"] or row["relicensed_by_project"])

class UnclearAwesomeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-unclear-awesome")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_dated_forum_parenthesis_is_authors_usage_not_quoted_speech(self):
        source_id = "early-src-unclear-awesome-forum-2013"
        forum = self.sources[source_id]
        self.assertEqual(forum["url"], "https://www.1point3acres.com/bbs/thread-65207-1-1.html")
        self.assertEqual(forum["supports"],
                         "一亩三分地主帖标注2013年5月17日21:13:31，现文中发帖人用“不明觉厉”调侃自己说的一长串话。")
        self.assertEqual(forum["limitations"],
                         "位置是发帖人的括注，不是正文转述的其他人物对白；页面时间属于主帖，不是这一行的编辑记录或首次使用时间。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_contemporaneous_reports_cover_meaning_but_not_original_movie_line(self):
        cns_id, movie_id = "early-src-unclear-awesome-cns-2013", "early-src-unclear-awesome-movie-attribution-2013"
        cns, movie = self.sources[cns_id], self.sources[movie_id]
        self.assertEqual(cns["url"], "https://www.chinanews.com.cn/lxsh/2013/06-20/4950819.shtml")
        self.assertEqual(cns["supports"],
                         "2013年6月20日中新网转述留学生在论坛遇到“不明觉厉”的经历，解释其为“虽不明，但觉厉”的缩写，并区分赞叹高手和调侃说话夸张两种语气。")
        self.assertEqual(cns["limitations"], "日期是中新网的报道时间；没有给出受访者所说论坛的原帖，也没有确定短语的首创。")
        self.assertEqual(movie["url"], "https://news.sohu.com/20131206/n391355219.shtml")
        self.assertEqual(movie["supports"],
                         "2013年12月6日刊出的《东方今报》盘点解释短式及两种语气，并把较长说法归到电影《食神》的对白。")
        self.assertEqual(movie["limitations"],
                         "此条登记的是报纸的归因；没有核对具体影片版本的原声或字幕，不据此把长说法和四字短式判为同处首次出现。")
        self.assertEqual(self.refs[cns_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.refs[movie_id]["claims"], ["meaning"])

    def test_yearbook_comment_is_distinct_from_list_and_platform_body(self):
        annual_id, bili_id = "early-src-unclear-awesome-annual-2013", "early-src-unclear-awesome-bili-fonts-2018"
        annual, bili = self.sources[annual_id], self.sources[bili_id]
        self.assertEqual(annual["url"], "https://www.chinanews.com/sh/2013/12-26/5665204.shtml")
        self.assertEqual(annual["supports"],
                         "2013年12月26日报道完整列出“汉语盘点2013”年度十大网络用语，没有“不明觉厉”；同文另将它列为当年流行的网络新成语。")
        self.assertEqual(annual["limitations"], "所指是不在这一活动的正式十大网络用语名单，不能扩展成没有进入任何榜单或未经媒体讨论。")
        self.assertEqual(self.refs[annual_id]["claims"], ["date"])
        self.assertEqual(bili["url"], "https://www.bilibili.com/opus/170275550408700744")
        self.assertEqual(bili["supports"],
                         "标注2018年10月2日的B站专栏cv1255409，作者现文用“不明觉厉”揶揄衣服上的印刷字体和英文注释。")
        self.assertEqual(bili["limitations"],
                         "词出现在作者撰写的专栏正文中；衣服文字为“全员恶人”，不是本词。页面不提供早期发帖或弹幕用词时间。")
        self.assertEqual(self.refs[bili_id]["claims"], ["meaning", "platform_usage"])

    def test_timeline_does_not_turn_early_circulation_into_first_use(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "一亩三分地标注2013年5月17日的主帖现文，用完整四字短式自嘲长句",
            "2013年6月20日中新网报道已解释该词的赞叹和调侃用法",
            "12月6日《东方今报》把较长说法归于电影《食神》；现有证据是报道所述，具体影片对白版本仍待核",
            "12月的“汉语盘点2013”年度十大网络用语未收本词，同期的名单报道另把它作为流行的网络新成语讨论",
            "B站专栏cv1255409（标注2018年10月2日）现文用它打趣印刷字体",
            "",
        ])
        self.assertEqual(self.entry["aliases"], ["虽不明但觉厉"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-unclear-awesome")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-unclear-awesome", "partial", ["origin"], "unknown"))

    def test_full_sources_are_cited_without_republishing_third_party_materials(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                record = rights[source_id]
                self.assertEqual(record["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(record["bundled_full_work"] or record["relicensed_by_project"])

class UniversalCelebrationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-universal-celebration")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_early_mentions_and_order_variant_are_not_original_artwork_evidence(self):
        july_id, banner_id = "early-src-universal-celebration-people-july-2013", "early-src-universal-celebration-welcome-2013"
        beijing_id = "early-src-universal-celebration-beijing-2013"
        july, banner, beijing = self.sources[july_id], self.sources[banner_id], self.sources[beijing_id]
        self.assertEqual(july["url"], "https://paper.people.com.cn/rmrbhwb/page/2013-07/22/05/hwbxzw722c.pdf#page=1")
        self.assertEqual(july["supports"], "刘菲在《人民日报海外版》2013年7月22日第05版的文章中，把“喜大普奔”列入当时流行的四字表达。")
        self.assertEqual(july["limitations"], "这是报纸文章中的例举和观察，不是网络社区的首发原帖、词语首创日期，也不是词典收词记录。")
        self.assertEqual(self.refs[july_id]["claims"], ["date"])
        self.assertEqual(banner["url"], "https://www.chinanews.com/edu/2013/08-30/5224198.shtml")
        self.assertEqual(banner["supports"], "2013年8月30日中新网转载《北京青年报》报道称，中国传媒大学新闻学院迎新横幅使用了倒序“普大喜奔”；报道还按该字序解释四组成语。")
        self.assertEqual(banner["limitations"], "日期是报道页面所标日期；登记的是报道转述的横幅用字，不把它当作横幅原件、制作时间或该写法首用。")
        self.assertEqual(self.refs[banner_id]["claims"], ["meaning", "date"])
        self.assertEqual(beijing["url"], "https://news.sciencenet.cn/htmlnews/2013/9/282174.shtm")
        self.assertEqual(beijing["supports"],
                         "2013年9月5日科学网转载《北京晚报》报道北大教学楼的书法作品时，并列“喜大普奔”和“普大喜奔”两种写法，解释了四组成语及庆祝分享、幸灾乐祸等用法。")
        self.assertEqual(beijing["limitations"], "两种字序是报道释义所列的写法；登记报道用字，不据此断定特定展品的实际落款或两个写法的出现先后。")
        self.assertEqual(self.refs[beijing_id]["claims"], ["meaning", "date"])

    def test_yearly_lists_are_independent_events_with_different_membership(self):
        rejected_id, listed_id = "early-src-universal-celebration-yw-2013", "early-src-universal-celebration-ifnews-2013"
        rejected, listed = self.sources[rejected_id], self.sources[listed_id]
        self.assertEqual(rejected["url"], "https://youth.wit.edu.cn/info/1003/2116.htm")
        self.assertEqual(rejected["supports"],
                         "武汉工程大学校团委标注2013年12月21日的转载，载有北京青年报记者对《咬文嚼字》编辑的采访：“喜大普奔”未进该刊2013年度十大流行语，文中所述理由涉及构词和表意。")
        self.assertEqual(rejected["limitations"], "页面标注为转载日；对应的是《咬文嚼字》独立评选，不是同年“汉语盘点”的年度十大网络用语。")
        self.assertEqual(listed["url"], "https://finance.people.com.cn/n/2013/1225/c1004-23937067.html")
        self.assertEqual(listed["supports"],
                         "《国际金融报》2013年12月25日的名单报道确认，12月20日“汉语盘点2013”发布的年度十大网络用语正式收录“喜大普奔”，并解释构词和用法。")
        self.assertEqual(listed["limitations"], "所述入选是该年度的传播记录；不是《咬文嚼字》名单，也不表示条目序号是流行度排名或词语首称。")
        self.assertEqual((self.refs[rejected_id]["claims"], self.refs[listed_id]["claims"]), (["date"], ["meaning", "date"]))

    def test_two_word_orders_have_direct_examples_in_separate_media(self):
        sports_id, bili_id = "early-src-universal-celebration-xinhua-go-2013", "early-src-universal-celebration-bili-film-2019"
        sports, bili = self.sources[sports_id], self.sources[bili_id]
        self.assertEqual(sports["url"], "https://sports.sina.com.cn/go/2013-12-23/10206949198.shtml")
        self.assertEqual(sports["supports"],
                         "标注2013年12月23日的新华社文章以“普大喜奔”形容中国围棋一年的比赛成绩，标题和正文都用这一字序。")
        self.assertEqual(bili["url"], "https://www.bilibili.com/opus/251972661675070919")
        self.assertEqual(bili["supports"],
                         "标注2019年5月11日的B站专栏cv2656793，在现文用“喜大普奔”表达对《千与千寻》引进内地的欣喜。")
        self.assertEqual(bili["limitations"], "核查的是专栏作者正文的用词，不是影片台词、弹幕发送记录或当前词句的编辑历史。")
        self.assertEqual([ref["source_id"] for ref in self.refs.values() if "platform_usage" in ref["claims"]], [bili_id])
        self.assertEqual(self.entry["aliases"], ["喜闻乐见大快人心普天同庆奔走相告", "普大喜奔"])

    def test_circulation_year_and_origin_gap_remain_distinct(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2013年7月22日《人民日报海外版》已把“喜大普奔”列作流行的四字表达",
            "8月30日中新网转载的《北京青年报》报道转述迎新横幅用“普大喜奔”，9月5日转载的《北京晚报》报道并列“喜大普奔”和“普大喜奔”两种字序；12月23日标注的新华社体育文章实际用“普大喜奔”庆祝围棋成绩",
            "年底《咬文嚼字》的年度十大流行语没有收录；12月20日另一个活动“汉语盘点2013”公布的年度十大网络用语收录“喜大普奔”",
            "B站专栏cv2656793（标注2019年5月11日）现文用它表达对电影引进的欣喜",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2013年有两种字序的报道、文章用例和年度传播记录；正式入选的字序是“喜大普奔”。造词原帖与两种字序的先后仍待考。")
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-universal-celebration")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-universal-celebration", "partial", ["origin"], "unknown"))

    def test_full_sources_keep_articles_and_artwork_external(self):
        registry = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in registry["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                record = rights[source_id]
                self.assertEqual(record["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(record["bundled_full_work"] or record["relicensed_by_project"])

class HakushinEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "extra-hakushin")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_ordinary_dictionary_and_literature_do_not_date_parenthetical_slang(self):
        dictionary_id, literary_id = "extra-src-hakushin-dictionary", "extra-src-hakushin-aozora"
        dictionary, literary = self.sources[dictionary_id], self.sources[literary_id]
        self.assertEqual(dictionary["url"], "https://kotobank.jp/word/%E8%BF%AB%E7%9C%9F-600268")
        self.assertEqual(dictionary["supports"], "两部词典的“迫真”条目解释了普通日语义：描写或表演逼近真实；以表演为例。")
        self.assertEqual(dictionary["limitations"], "核对的是普通词和词典例用，不能据此解释网络括号用法的形成历史。")
        self.assertEqual(literary["url"], "https://www.aozora.gr.jp/cards/001313/files/47780_58903.html")
        self.assertEqual(literary["supports"],
                         "正岡容的文章现存电子本，用普通词“迫真”评价落语名人的描写；页尾列出的底本亲本出版于1948年。")
        self.assertEqual(literary["limitations"], "日期是电子本所列底本亲本的出版信息；不把它作为该词初出、网络括号用法或现存电子文本版本的日期。")
        for source_id in (dictionary_id, literary_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning"])

    def test_japanese_dates_apply_to_pages_and_not_precise_coinage(self):
        slang_id, review_id = "extra-src-hakushin-slang", "extra-src-hakushin-hatena-review-2012"
        slang, review = self.sources[slang_id], self.sources[review_id]
        self.assertEqual(slang["url"], "https://netyougo.com/slang/5527.html")
        self.assertEqual(slang["supports"],
                         "页面标注2012年3月21日公开、2014年1月11日更新，现文说明台词末尾括号用法，并将该用法与特定视频二创语境联系起来。")
        self.assertEqual(slang["limitations"],
                         "条目是网络词解释及回顾归因；两日期为该页面标注，不是网络评论发送时间或该写法首用，页面中的示例不是原片原声。")
        self.assertEqual(review["url"], "https://samepa.hatenablog.com/entry/20121011/1349950497")
        self.assertEqual(review["supports"], "标注2012年10月11日的日语影评在当前标题末尾用“（迫真）”，正文以带反话的语气谈观影体验。")
        self.assertEqual(review["limitations"], "核对的是作者影评的现有标题与正文，不把页面日期当这个括号的编辑时间或把括号词写成影片对白。")
        for source_id in (slang_id, review_id):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_bilibili_old_metadata_and_new_full_prose_are_distinct(self):
        metadata_id, prose_id = "extra-src-hakushin-bili", "extra-src-hakushin-bili-rpg-2019"
        metadata, prose = self.sources[metadata_id], self.sources[prose_id]
        self.assertEqual(metadata["url"], "https://www.bilibili.com/video/BV1zs41127ug/")
        self.assertEqual(metadata["supports"], "原登记的B站投稿日期为2015年10月18日，登记时检索所见简介含“海浪声（迫真）”。")
        self.assertEqual(metadata["limitations"], "登记读取范围只到投稿元数据和检索时的简介。投稿时间不是简介词句的编辑时间；不作视频台词、音轨或弹幕证据。")
        self.assertEqual((metadata["access_level"], self.refs[metadata_id]["claims"]), ("metadata", ["platform_usage"]))
        self.assertEqual(prose["url"], "https://www.bilibili.com/opus/294581584812357657")
        self.assertEqual(prose["supports"],
                         "标注2019年9月2日的B站专栏cv3529794，作者现文在游戏全期简介的短评里用“(迫真)”标记调侃语气。")
        self.assertEqual(prose["limitations"], "词见专栏作者写下的节目简介文字，不作游戏对白、视频画面、编辑历史或弹幕发送记录。")
        self.assertEqual((prose["access_level"], self.refs[prose_id]["claims"]), ("full", ["meaning", "platform_usage"]))

    def test_ordinary_meaning_and_circulation_do_not_establish_an_origin_route(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "日语词典解释的是普通词；青空文库收录的正岡容《寄席風流》也用它评价落语描写",
            "日语网络释义页标注2012年3月公开、2014年1月更新，现文把句尾括号写法关联到相关二创；2012年10月标注的一篇日语影评的现标题直接使用该括号",
            "B站旧检索登记保留一条2015年10月投稿日期和当时看到的简介词句，投稿日期不能确定该词何时写入简介",
            "2019年9月2日标注的B站专栏cv3529794现文把它用作游戏短评的括号语气",
            "",
        ])
        self.assertEqual(self.entry["aliases"], ["（迫真）", "迫真演技", "迫真XX部"])
        self.assertEqual((self.entry["sensitivity"], self.entry["relations"]), (["成人来源语境"], ["extra-yajusenpai"]))
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "extra-hakushin")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("extra-hakushin", "partial", ["origin"], "unknown"))

    def test_lexical_references_keep_read_materials_external(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"],
                                 "metadata" if source_id == "extra-src-hakushin-bili" else "full")
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class ReverseQEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "extra-reverse-q")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_match_date_and_opponent_differ_from_the_next_group_game(self):
        source_id = "extra-src-reverse-worlds-schedule-2015"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://gol.gg/tournament/tournament-matchlist/World%20Championship%202015/")
        self.assertEqual(source["supports"],
                         "赛事资料把2015年10月3日第三比赛日的LGD对KT，与10月4日第四比赛日的TSM对LGD分列；两场不是同一局。")
        self.assertEqual(source["limitations"], "赛程表支持对阵与比赛日期，不呈现技能出手画面，也不记录说法何时出现。")
        self.assertEqual(self.refs[source_id]["claims"], ["date"])
        summary = self.entry["origin"]["summary"]
        self.assertEqual(summary.split("。"), [
            "2015年10月3日，S5全球总决赛小组赛第三比赛日，LGD对阵KT；10月4日TSM对阵LGD是另一场",
            "17173的10月5日同期报道把韦神的韦鲁斯“反向Q”写在对KT的场次",
            "触乐后来以“反向一箭”回顾这一操作",
            "标注2020年10月13日的B站专栏用“反向Q”作为小标题，也解释了打反方向时“致敬韦神”的调侃",
            "",
        ])

    def test_press_has_match_action_but_report_date_is_not_match_time(self):
        source_id = "extra-src-reverse-17173-2015"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://lol.17173.com/news/10052015/214553535.shtml")
        self.assertEqual(source["supports"],
                         "2015年10月5日的赛后报道，把韦神以韦鲁斯打反Q的操作写在LGD的第二场、对手KT一节；文中另列第三场对手TSM。")
        self.assertEqual(source["limitations"], "10月5日是报道日期。采报道对操作和对手的描述，不采作者对输赢原因、选手心态的推断。")
        self.assertEqual(self.refs[source_id]["claims"], ["origin", "meaning"])
        self.assertEqual({key for key, ref in self.refs.items() if "date" in ref["claims"]},
                         {"extra-src-reverse-worlds-schedule-2015"})
        later_id = "extra-src-reverse-chuapp-2019"
        later = self.sources[later_id]
        self.assertEqual(later["url"], "https://www.chuapp.com/article/286380.html")
        self.assertEqual(later["supports"], "2019年5月23日的回顾把“反向一箭”写作LGD对KT时韦神的操作，并注明韦鲁斯的Q是“穿刺之箭”。")
        self.assertEqual(later["limitations"], "这是编辑的事后回顾，非选手访谈或赛事录像；所配图片注明来自网络。")
        self.assertEqual(self.refs[later_id]["claims"], ["meaning"])

    def test_bilibili_column_is_later_prose_not_an_original_record(self):
        source_id = "extra-src-reverse-bili-2020"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://www.bilibili.com/opus/445607667326349802")
        self.assertEqual(source["supports"],
                         "标注2020年10月13日的B站专栏现文以“反向Q”为一节小标题，举LGD对KT作例，另把打反方向的技能和“致敬韦神”的调侃联系起来。")
        self.assertEqual(source["limitations"], "采专栏作者的标题和正文用法，不把它当作2015年站内原始记录、平台首发或最早的玩家用例。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "platform_usage"])

    def test_exact_date_anchors_the_event_without_assigning_a_bilibili_origin(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), ("2015-10-03", "exact", "uncertain"))
        self.assertEqual(self.entry["aliases"], ["韦神反向Q", "反向一箭"])
        self.assertEqual(self.entry["notes"], "2015年10月3日对应比赛，不是梗词首用日。赛事原录像中的画面时点和早期B站投稿或弹幕记录仍待定位。")
        view = matrix()
        row = next(item for item in view["research_queue"] if item["entry_id"] == "extra-reverse-q")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("extra-reverse-q", "partial", [], "exact"))
        cell = next(item for item in view["cells"] if (item["year"], item["category"]) == (2015, "esports"))
        self.assertIn("extra-reverse-q", cell["date_supported_entry_ids"])

    def test_replaced_sources_are_retired_with_only_metadata_and_links_for_new_sources(self):
        retired = {"extra-src-reverse-cnmo", "extra-src-reverse-18183"}
        records = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in records["sources"]}
        self.assertFalse(retired.intersection(self.sources) or retired.intersection(rights))
        self.assertEqual(len(self.refs), 4)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class ChenqieCannotEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-chenqie-cannot")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_series_premiere_and_episode_locator_are_not_a_line_timestamp(self):
        tvb, recap = "early-src-chenqie-tvb-2024", "early-src-chenqie-taisounds-2026"
        self.assertTrue(self.sources[tvb]["url"].startswith("https://www.tvb.com/dramanews-c/"))
        self.assertTrue(self.sources[tvb]["url"].endswith("-1002721"))
        self.assertEqual(self.sources[tvb]["limitations"],
                         "2011年对应整部剧首播，不是台词所在一集的首播日，也不是网络仿写出现时间；材料是播映方撰写的剧情介绍。")
        self.assertEqual(self.refs[tvb]["claims"], ["origin", "date"])
        self.assertEqual(self.sources[tvb]["supports"],
                         "2024年播映方的回顾写明剧集2011年首播，并把“臣妾做不到啊”归给蔡少芬饰演的皇后在与皇帝摊牌时所说。")
        self.assertEqual(self.sources[recap]["url"], "https://www.taisounds.com/news/content/107/239753")
        self.assertEqual(self.sources[recap]["limitations"],
                         "第72集是盘点采用的集号；本页是剧情盘点，不用于设定其他播出版集号、播放器秒数或首播日期。")
        self.assertEqual(self.refs[recap]["claims"], ["origin"])
        self.assertEqual(self.sources[recap]["supports"],
                         "2026年2月13日的盘点将皇后向皇帝坦陈想恨他却做不到的场面列在第72集，栏目小标题使用“臣妾做不到啊”。")

    def test_same_day_press_is_two_distinct_circulation_observations(self):
        cnr, sina = "early-src-chenqie-cnr-2013", "early-src-chenqie"
        self.assertEqual(self.sources[cnr]["url"], "https://www.cnr.cn/jyxw/20130504/t20130504_512506900.shtml")
        self.assertEqual(self.sources[cnr]["limitations"],
                         "09:08为此转载页的时间；报道展示当时的传播和报道中的网友用例，不把配图认作第一张表情包或替代原帖。")
        self.assertEqual(self.sources[sina]["url"], "https://ent.sina.com.cn/v/h/w/2013-05-04/15463913032.shtml?from=wap")
        self.assertEqual(self.sources[sina]["limitations"],
                         "微博是由新闻转引；报道日期和报道所称的上午不能用来断定仿写首用，宣传对象也不是这句台词原属的《甄嬛传》。")
        self.assertIn("2013年5月4日09:08", self.sources[cnr]["supports"])
        self.assertIn("2013年5月4日15:46的报道引述蔡少芬当日上午的微博", self.sources[sina]["supports"])
        for source_id in (cnr, sina):
            self.assertEqual((self.sources[source_id]["access_level"], self.refs[source_id]["claims"]), ("full", ["meaning", "date"]))

    def test_early_platform_metadata_differs_from_later_article_wording(self):
        bvid, short, full = "early-src-chenqie-bili", "early-src-chenqie-bili-scene-2019", "early-src-chenqie-bili-yixiu-2021"
        self.assertEqual(self.sources[bvid]["url"], "https://www.bilibili.com/video/BV1ds411Z74o/")
        self.assertEqual(self.sources[bvid]["supports"],
                         "既有投稿登记为2013年5月11日，含“甄嬛传”标签；搜索索引所见标题以“可是臣妾做不到啊”开头。")
        self.assertEqual(self.sources[bvid]["limitations"],
                         "记录的是早期投稿日期和索引所见标题，不证明标题在上传时就是这个版本，也不提供原剧台词或弹幕发送时间。")
        self.assertEqual(self.sources[short]["url"], "https://www.bilibili.com/read/cv2188451/")
        self.assertEqual(self.sources[short]["supports"], "标注2019年3月3日的专栏cv2188451，作者现文提到“臣妾做不到”表情包，并把它和第72集的场面联系起来。")
        self.assertEqual(self.sources[full]["url"], "https://www.bilibili.com/opus/543584040381419109")
        self.assertEqual(self.sources[full]["supports"], "标注2021年7月4日的B站专栏现文，在对宜修的剧情解读中写到完整词形“臣妾做不到啊”。")
        for source_id in (bvid, short, full):
            self.assertEqual(self.refs[source_id]["claims"], ["platform_usage"])
            self.assertEqual(self.sources[source_id]["access_level"], "metadata" if source_id == bvid else "full")

    def test_summary_separates_the_earliest_material_from_later_reuse(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "TVB的播映介绍记载《甄嬛传》2011年首播，把这句台词归给扮演宜修皇后的蔡少芬；《太報》的剧情盘点把相应场面列为第72集",
            "2013年5月4日09:08标注的《扬子晚报》转载已报道网友用该句配图和仿写",
            "同日15:46的新浪娱乐报道另转引蔡少芬当日上午套用该句宣传《金枝欲孽2》的微博",
            "B站既有登记中的2013年5月11日是投稿日期；2019年和2021年两篇专栏的现存正文分别见到短式和完整词形",
            "",
        ])
        self.assertEqual(self.entry["aliases"], ["臣妾做不到"])
        self.assertEqual(self.entry["notes"],
                         "2011年是全剧首播年，2013年5月的日期指同期报道和投稿，属于不同传播节点。台词所在一集的首播日、最初的表情包原帖及早期B站标题的修订时间仍待查。")
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-chenqie-cannot")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-chenqie-cannot", "partial", [], "unknown"))

    def test_materials_are_linked_not_bundled(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 7)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class OwnBGMEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-own-bgm")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_press_short_form_and_end_credit_cover_are_not_full_phrase_or_scene_audio(self):
        sina, bjnews = "early-src-bgm-sina-2015", "early-src-bgm-bjnews-2015"
        self.assertEqual(self.sources[sina]["url"], "https://ent.sina.com.cn/m/c/2015-10-09/doc-ifxirmqc4966914.shtml?from=wap")
        self.assertEqual(self.sources[sina]["supports"],
                         "2015年10月9日的新浪娱乐标题以短式“自带BGM”写尹正，正文把袁华与其出场伴随的《一剪梅》联系起来。")
        self.assertEqual(self.sources[sina]["limitations"],
                         "标题使用“自带BGM”，不是完整的“自带BGM的男人”；日期指这篇报道，不指电影首次上映或该词首用。")
        self.assertEqual(self.sources[bjnews]["url"], "https://ent.sina.cn/2015-10-14/detail-ifxirmra0125892.d.html")
        self.assertEqual(self.sources[bjnews]["supports"],
                         "2015年10月14日刊载的《新京报》采访把袁华几段出场与《一剪梅》相联系，并引导演闫非说明黄渤和左小祖咒的合唱版本用于片尾。")
        self.assertEqual(self.sources[bjnews]["limitations"],
                         "采访中角色的背景音乐和片尾合唱各有用途；不据此确定角色每次出场的录音版本、逐场秒数或台词。")
        for source_id in (sina, bjnews):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_contemporary_full_phrase_labels_chow_not_a_real_esports_playlist(self):
        source_id = "early-src-bgm-2015"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://lol.17173.com/news/12312015/101010427.shtml")
        self.assertEqual(source["supports"],
                         "2015年12月31日的17173原创文，先把周润发称为“自带BGM的男人”，随后假设电竞选手出场可配什么歌。")
        self.assertEqual(source["limitations"], "影视例子和电竞配乐设想分开；文章没有说这些歌在真实比赛中播放，也不是称谓首创记录。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_bilibili_description_and_other_title_are_not_dated_wording(self):
        film, series = "early-src-bgm-bili", "early-src-bgm-bili-skam-2018"
        self.assertEqual(self.sources[film]["url"], "https://www.bilibili.com/video/av3450230/")
        self.assertEqual(self.sources[film]["title"], "〖夏洛特烦恼CUT〗一剪梅BOY袁华 〖尹正〗")
        self.assertEqual(self.sources[film]["supports"], "B站av3450230标注2015年12月25日投稿，现简介称袁华为“自带BGM的男人”，现标题写“一剪梅BOY袁华”。")
        self.assertEqual(self.sources[film]["limitations"],
                         "完整短语在简介而非现标题；投稿日期不能确定标题或简介的文字版本，页面文字不替代视频音轨、原电影对白或弹幕记录。")
        self.assertEqual(self.sources[series]["url"], "https://www.bilibili.com/video/BV1ws411A7MD/")
        self.assertEqual(self.sources[series]["supports"], "B站稿件BV1ws411A7MD标注2018年7月26日投稿，现标题为《SKAM》的William使用完整短语。")
        self.assertEqual(self.sources[series]["limitations"], "词形见稿件现标题，不以投稿日倒推标题改动；页面文字不等同原剧配乐、对白或视频音轨。")
        for source_id in (film, series):
            self.assertEqual((self.sources[source_id]["access_level"], self.refs[source_id]["claims"]), ("metadata", ["platform_usage"]))

    def test_summary_separates_observed_uses_from_an_origin_claim(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2015年10月9日，新浪娱乐标题以短式“自带BGM”写尹正，正文把他饰演的袁华与《一剪梅》联系起来；10月14日刊载的《新京报》采访把袁华几段出场的背景音乐和片尾的合唱版本分开介绍",
            "B站av3450230标注12月25日投稿，现简介用完整说法称呼袁华",
            "12月31日，17173作者把完整说法用在周润发身上，又假设给电竞选手配出场音乐",
            "另一条标注2018年7月26日投稿的B站稿件，现标题以完整说法形容《SKAM》的William",
            "",
        ])
        self.assertEqual((self.entry["aliases"], self.entry["tags"]), (["自带BGM"], ["一剪梅BOY"]))
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-own-bgm")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-own-bgm", "partial", ["origin", "platform_usage"], "unknown"))

    def test_only_metadata_and_links_are_retained(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 5)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class XueyiDoorEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-xueyi-door")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_newspaper_archive_dates_whole_show_schedule_not_the_scene(self):
        source_id = "early-src-xueyi-udn-2001"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://time.udn.com/udntime/story/122834/7075588?from=udn-last-newnews_ch8009")
        self.assertEqual(source["supports"],
                         "2023年4月6日的报系档案重刊《联合报》2001年4月3日第26版原稿，记载《情深深雨濛濛》当晚在台湾中视开播的排播。")
        self.assertEqual(source["limitations"],
                         "2001年4月3日是原报日期和所载全剧在中视的开播安排；2023年是档案网页日期。两者都不是敲门一幕播出或改编传播的日期。")
        self.assertEqual(self.refs[source_id]["claims"], ["date"])

    def test_interview_attributes_one_remix_and_separates_two_retweets(self):
        source_id = "early-src-xueyi"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://ent.sina.com.cn/v/m/2012-09-14/17083742189.shtml?from=wap")
        self.assertEqual(source["supports"],
                         "新浪2012年9月14日转载的《新京报》采访报道把具体改编《你有本事抢男人》归于受访者“男孩臭臭”：他剪辑《情深深雨濛濛》中雪姨敲门的镜头并配节奏。报道分别记载8月28日王琳转发虚拟专辑封面，以及后来有网友把MV发到微博、王琳又转发视频。")
        self.assertEqual(source["limitations"],
                         "同篇采访的两个转发对象不同。报道提到初拟投一家弹幕网站未过审，未说是哪一家；归属限该改编，不据此定全网首传、B站原作者投稿或精确上传时间。")
        self.assertEqual((source["access_level"], self.refs[source_id]["claims"]), ("full", ["meaning", "origin", "date"]))
        self.assertEqual(self.refs[source_id]["note"],
                         "采访正文区分表情截图、虚拟专辑封面与电音改编；9月14日是转载页所标日期。")

    def test_platform_index_and_later_reuse_article_are_different_materials(self):
        bili_id, reuse_id = "early-src-xueyi-bili-2012", "early-src-xueyi-newrank-2017"
        bili, reuse = self.sources[bili_id], self.sources[reuse_id]
        self.assertEqual(bili["url"], "https://www.bilibili.com/video/BV1nx411F7fM/")
        self.assertEqual(bili["supports"], "公开索引列B站稿件BV1nx411F7fM，标题含《你有本事抢男人》，页面索引显示投稿时间2012年9月5日15:44:32。")
        self.assertEqual(bili["limitations"], "限搜索索引中的标题和投稿时间，不把它当作已经核对的完整视频、作者原始投稿、全网首发或标题编辑时间。")
        self.assertEqual((bili["access_level"], self.refs[bili_id]["claims"]), ("metadata", ["platform_usage"]))
        self.assertEqual(reuse["url"], "https://www.newrank.cn/article/detail/3239")
        self.assertEqual(reuse["supports"],
                         "2017年1月18日的文章把《雪姨敲门》称为一段鬼畜旋律，报道百雀羚广告《过年不开心》片首用了这一旋律。")
        self.assertEqual(reuse["limitations"], "仅用于定位媒体所记的后续广告借用和当时名称，不据此断言广告音轨与2012年改编逐段同一或确定授权。")
        self.assertEqual((reuse["access_level"], self.refs[reuse_id]["claims"]), ("full", ["meaning", "date"]))

    def test_independent_nodes_leave_publication_and_platform_gaps(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "《联合报》2001年4月3日的档案原稿记载《情深深雨濛濛》当晚在台湾中视的开播安排",
            "新浪2012年9月14日转载的《新京报》采访报道把敲门镜头的电音改编《你有本事抢男人》归于受访者“男孩臭臭”，并把王琳8月28日转发虚拟专辑封面和后来转发MV分开记载",
            "B站公开索引另列一条标注2012年9月5日投稿的同名稿件",
            "2017年新榜报道已用《雪姨敲门》称呼这段鬼畜旋律，并记下广告中的再使用",
            "",
        ])
        self.assertEqual((self.entry["aliases"], self.entry["sensitivity"]), (["开门啊", "你有本事开门啊"], ["催促骚扰"]))
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-xueyi-door")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-xueyi-door", "partial", ["platform_usage"], "unknown"))

    def test_links_and_rights_do_not_bundle_drama_remix_or_advertisement(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 4)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class YuanfangEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-yuanfang")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_actor_distinguishes_network_short_phrase_from_script_patterns(self):
        source_id = "early-src-yuanfang-correction"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://ent.sina.com.cn/v/m/2012-10-26/13483772999.shtml")
        self.assertEqual(source["supports"],
                         "新浪2012年10月26日转载的《新京报》采访报道中，张子健说网络流行的短句“元芳，你怎么看”并非原剧逐字台词，并举“元芳，此事如何如何”“元芳，依你之见”等相近问法；梁冠华回顾了以提问推进推理的固定句式。")
        self.assertEqual(source["limitations"],
                         "短句与剧中近似问话的区别归于受访者说明。文章交代的短句和截图不是全系列逐集核对，也不证明网络首用。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])
        self.assertEqual(self.refs[source_id]["note"],
                         "张子健分开网络短句和近似台词，梁冠华解释提问推进推理；10月26日是新浪转载页所标日期。")

    def test_early_reporting_records_actual_wording_and_varied_use(self):
        october16, october20 = "early-src-yuanfang-huaxi-2012", "early-src-yuanfang-dongnan-2012"
        self.assertEqual(self.sources[october16]["url"], "https://www.chinanews.com/cul/2012/10-16/4249608.shtml")
        self.assertEqual(self.sources[october16]["supports"],
                         "中国新闻网2012年10月16日转载《华西都市报》的文章，记录网友用“元芳，你怎么看”及“元芳，此事你怎么看”搭配玩笑回答。")
        self.assertEqual(self.sources[october16]["limitations"],
                         "采新闻所记的两种网络例子，不采同文将流行短句直接等同于原剧对白的概括；刊载日期只是传播记录。")
        self.assertEqual(self.sources[october20]["url"], "https://www.chinanews.com/cul/2012/10-20/4263167.shtml")
        self.assertEqual(self.sources[october20]["supports"],
                         "2012年10月20日的报道转引宣传活动嘉宾亮相和赞美厦门的两则微博，均以“元芳，你怎么看？”结尾。")
        self.assertEqual(self.sources[october20]["limitations"],
                         "两则微博来自报道转引；用来说明句式也可调侃式征询或招呼读者，而非只有怀疑案情一种用法。")
        for source_id in (october16, october20):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning", "date"])

    def test_different_award_organizers_and_word_forms_stay_separate(self):
        han, yao = "early-src-yuanfang-hypd-xinhua-2012", "early-src-yuanfang-yaowen-2012"
        self.assertEqual(self.sources[han]["url"], "https://www.xinhuanet.com/politics/2012-12/20/c_114103045.htm")
        self.assertEqual(self.sources[han]["supports"],
                         "2012年12月20日新华社记者报道“汉语盘点2012”当日揭晓；“元芳你怎么看”入选年度十大网络用语，另一个类别的十大新词语列“元芳体”。")
        self.assertEqual(self.sources[yao]["url"], "https://blog.sina.com.cn/s/blog_4c0596f60101g1o5.html")
        self.assertEqual(self.sources[yao]["supports"], "编辑部2012年12月30日公布的“2012年十大流行语”列出带逗号的“元芳，你怎么看？”。")
        self.assertEqual(self.sources[yao]["limitations"],
                         "采用编辑部公布的入选事实，不采用同页对原剧台词和最初网络评论的归因；这份榜单和12月20日的汉语盘点评选不同。")
        for source_id in (han, yao):
            self.assertEqual(self.refs[source_id]["claims"], ["date"])

    def test_bilibili_written_review_is_not_original_dialogue_or_comment(self):
        source_id = "early-src-yuanfang-bili-zhenhunjie-2020"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://www.bilibili.com/opus/343823298964879568")
        self.assertEqual(source["supports"],
                         "页面标注2020年1月13日的B站专栏，在点评《镇魂街》第二季时，正文图下有作者写的无逗号问句“元芳你怎么看？”。")
        self.assertEqual(source["limitations"],
                         "页面日期不是单句写入时间；这里采评论文章现文，不作《镇魂街》或《神探狄仁杰》原声、图像字幕或弹幕证据。")
        self.assertEqual((source["access_level"], self.refs[source_id]["claims"]), ("full", ["meaning", "platform_usage"]))

    def test_2012_is_a_circulation_year_not_verified_first_use(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2012年10月16日的《华西都市报》转载已记下网友用长短问句和玩笑答案；10月20日报道又转引了把短句用于活动和赞美的微博",
            "新浪10月26日转载的《新京报》采访报道中，张子健把网络短句与剧中相近问话区分开",
            "12月20日“汉语盘点2012”的年度十大网络用语列无逗号写法；12月30日《咬文嚼字》年度十大流行语列带逗号写法",
            "一篇页面标注2020年1月13日的B站《镇魂街》评论，在正文图下使用无逗号写法",
            "",
        ])
        self.assertEqual(self.entry["aliases"], ["元芳体", "元芳此事你怎么看"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-yuanfang")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-yuanfang", "partial", ["origin"], "unknown"))
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 6)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class ArrowKneeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-arrow-knee")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_developer_attributes_literal_line_and_publisher_dates_game_release(self):
        launch, quote = "early-src-arrow-bethesda-launch-2016", "early-src-arrow-bethesda-quote-2021"
        self.assertEqual(self.sources[launch]["url"], "https://bethesda.net/zh-CN/news/share-your-skyrimmemories")
        self.assertEqual(self.sources[launch]["supports"], "Bethesda的回顾记载《上古卷轴5：天际》原版在2011年11月11日全球发行。")
        self.assertEqual(self.sources[launch]["limitations"], "2011年11月11日指游戏原版发行，不是中文翻译、网络套用或者在B站首用的时间。")
        self.assertEqual(self.refs[launch]["claims"], ["date"])
        self.assertEqual({key for key, ref in self.refs.items() if "date" in ref["claims"]}, {launch})
        self.assertEqual(self.sources[quote]["url"], "https://bethesda.net/en-US/news/how-an-arrow-in-the-knee-made-its-way-to-skyrim")
        self.assertEqual(self.sources[quote]["supports"],
                         "Bethesda 2021年11月9日采访回顾，将卫兵对白归于游戏设计师埃米尔·帕利亚鲁洛。官方写法是“an arrow in the knee”；文章据作者说明，意为膝盖确实中箭，不是求婚或结婚的暗语。")
        self.assertEqual(self.refs[quote]["claims"], ["meaning", "origin"])
        self.assertEqual(self.sources[quote]["limitations"],
                         "这是开发者对落笔用意的回顾；文章日期不是台词写作日期，也不用于确认网上最早的帖子或视频。")

    def test_contemporary_english_and_chinese_posts_are_separate_wordings(self):
        en, zh, press = "early-src-arrow-ars-2011", "early-src-arrow-bangumi-2011", "early-src-arrow"
        self.assertEqual(self.sources[en]["url"], "https://arstechnica.com/civis/threads/elder-scrolls-v-skyrim-11-11-11.1130618/page-162")
        self.assertEqual(self.sources[en]["supports"],
                         "Ars OpenForum第162页标注2011年12月1日的第6459楼转述卫兵句子，把原作中连接两句的“then”换成“until”。")
        self.assertEqual(self.sources[zh]["url"], "https://bgm.tv/subject/topic/1685")
        self.assertEqual(self.sources[en]["limitations"],
                         "日期是这条论坛回复的页面日期，不能用讨论串开帖时间替代；网友转述的连词不替代官方台词，也不代表英语网络首见。")
        self.assertEqual(self.sources[zh]["supports"], "2011年12月3日13:41标注的中文游戏讨论主题，作者先说自己很少玩游戏、不知道这个梗，再用“直到我膝盖中了一箭”结尾。")
        self.assertEqual(self.sources[zh]["limitations"], "这是原主题帖的页面时间和作者写下的中文仿句，不是官方中文译本或首用证明；不据末尾链接断定AcFun早期原页内容。")
        self.assertEqual(self.sources[press]["url"], "https://games.sina.com.cn/j/n/2011-12-07/1031558384.shtml")
        self.assertEqual(self.sources[press]["supports"],
                         "2011年12月7日新浪游戏文章记录了“膝盖中箭”简式、中文卫兵译句和网友把意外受阻套入不同语境的造句。")
        self.assertEqual(self.sources[press]["limitations"],
                         "采用同期文章中的传播和词形，不把它对某个YouTube小提琴视频评论的归因当作唯一最先的网络用例，也不以其中文措辞替代原作版本。")
        for source_id in (en, zh, press):
            self.assertEqual(self.refs[source_id]["claims"], ["meaning"])

    def test_later_bilibili_headline_does_not_supply_original_audio(self):
        source_id = "early-src-arrow-bili-music-2018"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://www.bilibili.com/opus/151577264258574712")
        self.assertEqual(source["supports"],
                         "标注2018年8月13日的B站专栏现标题用“我的膝盖中了一箭”作《上古卷轴5：天际》主题曲推荐的一部分。")
        self.assertEqual(source["limitations"], "采现有专栏标题与正文主题，不核定乐曲音轨、稿件标题写入的时间或B站最早的说法。")
        self.assertEqual((source["access_level"], self.refs[source_id]["claims"]), ("full", ["platform_usage"]))

    def test_match_of_source_date_preserves_first_use_gap(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), ("2011-11-11", "exact", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "Bethesda记载《上古卷轴5：天际》于2011年11月11日全球发行",
            "开发者回顾称，埃米尔·帕利亚鲁洛写了卫兵说起曾经冒险、后来膝盖中箭的对白；受访者确认是字面伤势，并非求婚暗语",
            "2011年12月1日Ars OpenForum的回帖以“until”转述，12月3日Bangumi原帖已经把中文尾句套进自己的话",
            "新浪游戏12月7日记录中文造句，B站一篇标注2018年8月13日的专栏以该句推荐游戏主题曲",
            "",
        ])
        self.assertEqual(self.entry["aliases"], ["膝盖中箭", "直到我的膝盖中了一箭"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-arrow-knee")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-arrow-knee", "partial", [], "exact"))

    def test_links_do_not_bundle_copyrighted_dialogue_or_game_audio(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 6)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class EquipmentOKEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-equipment-ok")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_early_chinese_post_distinguishes_question_and_two_answers(self):
        source_id = "early-src-equipment-ptt-2010"
        source = self.sources[source_id]
        self.assertEqual(source["url"], "https://www.ptt.cc/bbs/FJU_Psy95/M.1287243816.A.F96.html")
        self.assertEqual(source["supports"],
                         "页面标注2010年10月16日23:43:34的原帖，写出繁体问句“這樣的裝備沒問題嗎”，并用中文叙述自信回答、失败倒带和改求最好装备。")
        self.assertEqual(source["limitations"],
                         "所读是发帖者的中文复述及页面时间；帖中所链预告不当作正式中文译本，帖子也不能证明最早中文用例。")
        self.assertEqual(self.refs[source_id]["claims"], ["meaning"])

    def test_original_trailer_and_japanese_award_are_separate(self):
        trailer, award = "early-src-equipment-mynavi-2010", "early-src-equipment-hatena-award-2010"
        self.assertEqual(self.sources[trailer]["url"], "https://news.mynavi.jp/article/20101022-nico_guide/")
        self.assertEqual(self.sources[trailer]["supports"],
                         "2010年10月22日报道把《El Shaddai》路西法版标作E3 2010公开的官方预告，并举当时niconico把问题句式改编进作品名的用例。")
        self.assertEqual(self.sources[trailer]["limitations"],
                         "依据是报道和其中刊出的标题，不以报道日补预告片的首发日，也不把所列二创当原预告或B站稿件。")
        self.assertEqual(self.sources[award]["url"], "https://hatenanews.com/articles/201012/2079")
        self.assertEqual(self.sources[award]["supports"], "2010年12月2日的报道记载同日公布的日本“ネット流行語大賞2010”金奖是日文问句“そんな装備で大丈夫か？”。")
        self.assertEqual(self.sources[award]["limitations"], "获奖者是日文问句，不是伊诺克的回答或中文空耳；奖项说明当年流行，不说明首用时间。")
        self.assertEqual(self.refs[award]["claims"], ["date"])

    def test_author_interviews_and_chinese_homophone_do_not_date_the_trailer(self):
        jp, zh, press = "early-src-equipment-denfami-2021", "early-src-equipment-gcores-2022", "early-src-elshaddai"
        self.assertEqual(self.sources[jp]["url"], "https://news.denfaminicogamer.jp/interview/210902b")
        self.assertEqual(self.sources[jp]["supports"],
                         "2021年9月2日的采访中，导演竹安佐和记回顾自己构思含日文问句和“大丈夫だ、問題ない”答话的E3预告分镜；文章另记载日本家用机原版的发售日为2011年4月28日。")
        self.assertEqual(self.sources[jp]["limitations"],
                         "受访者的回忆支持预告台词设计；2011年4月28日是日本家用机原版发售日，不是全球各版同日、预告首发日或中文翻译出现日。")
        self.assertEqual(self.sources[zh]["url"], "https://www.gcores.com/articles/146618")
        self.assertEqual(self.sources[zh]["supports"],
                         "2022年1月22日的机核采访中，采访者用中文问句“这样的装备没问题吗”提问；竹安佐和记在开场问候里使用“大丈夫，萌大奶”。")
        self.assertEqual(self.sources[zh]["limitations"],
                         "取采访中的中文译法和空耳用例；采访者写的日语问句助词与日文报道原句不同，不用来改写原预告，也不证明空耳首创。")
        self.assertEqual(self.sources[press]["url"], "https://www.shoutanjjj.com/archives/8674")
        self.assertEqual(self.sources[press]["limitations"], "是中文回顾和解释，不当作2010年首发预告原片、官方中文译本、空耳首见或对宣传素材的授权。")
        self.assertEqual(self.refs[jp]["claims"], ["origin", "meaning"])
        self.assertEqual(self.refs[zh]["claims"], ["meaning"])
        self.assertEqual(self.refs[press]["claims"], ["meaning"])

    def test_attested_history_leaves_the_bilibili_path_open(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), ("2010", "year", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2010年日文报道将《El Shaddai》路西法版列为E3官方预告，并记录了niconico二创如何套用提问句式",
            "2010年10月16日的PTT原帖已经写出繁体问句，描述伊诺克先答没问题，失败重来时改为索要最好的装备",
            "12月2日公布的日本网络流行语大赏，获得金奖的是日语问句",
            "竹安佐和记2021年回忆在E3预告中设计这段日语问答，2022年又在机核采访的开场问候中使用中文空耳",
            "",
        ])
        self.assertEqual((self.entry["aliases"], self.entry["relations"]), ([], ["early-soramimi"]))
        self.assertEqual(self.entry["tags"], ["大丈夫，没问题", "大丈夫萌大奶", "给我最好的"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-equipment-ok")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-equipment-ok", "partial", ["platform_usage"], "year"))

    def test_links_and_rights_do_not_bundle_game_or_trailer(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 6)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(self.sources[source_id]["access_level"], "full")
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class AreYouOKEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-are-you-ok")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_launch_and_original_speech_reporting_precede_the_remix(self):
        with self.subTest(source_id="early-src-areyouok-indian-express-2015"):
            source_id = "early-src-areyouok-indian-express-2015"
            self.assertEqual(self.sources[source_id]["url"], "https://indianexpress.com/article/technology/mobile-tabs/live-xiaomis-mi-4i-is-all-set-to-launch-in-delhis-siri-fort/")
            self.assertEqual(self.sources[source_id]["supports"],
                             "2015年4月23日首刊的现场记录记载小米在新德里举行Mi 4i发布会，现场有雷军和雨果·巴拉。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "4月23日是新德里活动日期；页面之后有更新。把发布会本身和月底B站混剪分开，不据现场简报校订逐字发言。")
            self.assertEqual(self.refs[source_id]["claims"], ["origin"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")
        with self.subTest(source_id="early-src-areyouok-ifeng-2015"):
            source_id = "early-src-areyouok-ifeng-2015"
            self.assertEqual(self.sources[source_id]["url"], "https://tech.ifeng.com/c/7eWtmr5PkGP")
            self.assertEqual(self.sources[source_id]["supports"],
                             "凤凰科技2015年4月27日报道原发布会片段已在网上传播，分别写到开场问候“How are you？”和后来对观众说的“Are you OK？”。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "4月27日是报道日期；报道说的是发布会片段及当事人的回复，不是4月30日的调音作品或官方逐字稿。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning","origin"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")

    def test_interviews_distinguish_source_video_and_new_work(self):
        with self.subTest(source_id="early-src-areyouok-sina-interview-2015"):
            source_id = "early-src-areyouok-sina-interview-2015"
            self.assertEqual(self.sources[source_id]["url"], "https://d.tech.sina.com.cn/contribute/post/detail/i/2015-05-06/pid_8478059.htm?_m=wap")
            self.assertEqual(self.sources[source_id]["supports"],
                             "2015年5月6日的文章明确记载Mr.Lemon 4月30日上传到B站；访谈中，作者说在B站发布会实录看到素材，选Lou Bega的《Angelina》对齐发言节奏并调音。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "采访提供作者对素材和制作的说明，非原稿或音轨校验。发布会实录是素材页面，和4月30日的B站音乐改编不是同一稿件。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning","origin","date"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")
        with self.subTest(source_id="early-src-areyouok"):
            source_id = "early-src-areyouok"
            self.assertEqual(self.sources[source_id]["url"], "https://finance.cnr.cn/gs/20150506/t20150506_518477239.shtml")
            self.assertEqual(self.sources[source_id]["supports"],
                             "2015年5月6日央广网报道并引述Mr Lemon说法，记载他以雷军印度发布会发言为素材、4月30日将改编上传至网上；作者说创作不是受托宣传。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "报道日期与改编上传日期不同；不把作者说的制作动机、报道所述的转载现象当作可转授的音乐、视频或肖像权许可。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning","origin","date"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")

    def test_original_metadata_and_later_platform_prose_are_distinct(self):
        with self.subTest(source_id="early-src-areyouok-bili"):
            source_id = "early-src-areyouok-bili"
            self.assertEqual(self.sources[source_id]["url"], "https://www.bilibili.com/video/BV1es411D7sW/")
            self.assertEqual(self.sources[source_id]["supports"],
                             "既有索引登记显示Mr.Lemon的BV1es411D7sW投稿日期为2015年4月30日，标题使用“跟着雷总摇起来”和“Are you OK”。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "只采既有索引登记的标题和投稿日，不据此核定视频音轨、标题写入时刻或弹幕。")
            self.assertEqual(self.refs[source_id]["claims"], ["platform_usage","date"])
            self.assertEqual(self.sources[source_id]["access_level"], "metadata")
        with self.subTest(source_id="early-src-areyouok-bili-review-2022"):
            source_id = "early-src-areyouok-bili-review-2022"
            self.assertEqual(self.sources[source_id]["url"], "https://www.bilibili.com/opus/650669004222889986")
            self.assertEqual(self.sources[source_id]["supports"],
                             "标注2022年4月19日的B站专栏正文提到Mr.Lemon的改编，并写出含“跟着雷总摇起来”和“Are you OK”的标题。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "用于核实站内文章正文对作品题名的使用，不用作者文章替代2015年原稿、全站实时数据或官方榜单。")
            self.assertEqual(self.refs[source_id]["claims"], ["platform_usage"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")

    def test_bilibili_origin_only_applies_to_specific_remix(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), ("2015-04-30", "exact", "origin"))
        self.assertEqual(origin["summary"].split("。"), [
            "2015年4月23日小米在新德里发布Mi 4i，4月27日凤凰科技已报道雷军在发布会片段中说的“Are you OK”",
            "Mr.Lemon后来用发言和《Angelina》配成鬼畜；5月6日新浪科技访谈文章与B站投稿索引将这支改编的上传标为4月30日",
            "2022年B站专栏的现存正文仍以作品题名引用这句短语",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "4月23日是发布会，4月30日是Mr.Lemon改编的上传日；B站起点针对这支改编，不指英语问候本身。作品名与4月30日上传可由索引和采访对照，作品音轨和画面不由这些文字材料核定。")
        self.assertEqual(self.entry["aliases"], ["RUOK", "雷军Are you OK", "跟着雷总摇起来"])
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-are-you-ok")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-are-you-ok", "partial", [], "exact"))

    def test_rights_do_not_bundle_original_speech_remix_or_music(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        self.assertEqual(len(self.refs), 6)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class DaliEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-dali")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_first_written_record_differs_from_later_circulation(self):
        with self.subTest(source_id="early-src-dali-chinanews-2013"):
            source_id = "early-src-dali-chinanews-2013"
            self.assertEqual(self.sources[source_id]["url"], "https://www.chinanews.com/fz/2013/12-18/5631840.shtml")
            self.assertEqual(self.sources[source_id]["supports"],
                             "2013年12月18日中新网转载的《沈阳晚报》文字问答中，受访者的话包含“大力出奇迹”；文章称采访问答发生于前一日上午。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "12月18日对应可查的报道刊载，不是视频拍摄、首播或该表达最初创作的时间；引语只定位采访中的词形与语境。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning","date"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")
        with self.subTest(source_id="early-src-dali"):
            source_id = "early-src-dali"
            self.assertEqual(self.sources[source_id]["url"], "https://news.enorth.com.cn/system/2014/01/28/011645231.shtml")
            self.assertEqual(self.sources[source_id]["supports"],
                             "北方网2014年1月28日转载《沈阳晚报》对“大力哥”的后续采访，回顾同名网络视频在2014年元旦时传播。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "后续采访与此前刊有该短语的文字采访不同；2014年元旦是该报道所述的走红时间，不作原视频首播日或最早站内时间。")
            self.assertEqual(self.refs[source_id]["claims"], ["date"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-dali-chinanews-2013", "early-src-dali"})

    def test_platform_metadata_does_not_prove_video_content_or_edit_date(self):
        with self.subTest(source_id="early-src-dali-bili-remix-2018"):
            source_id = "early-src-dali-bili-remix-2018"
            self.assertEqual(self.sources[source_id]["url"], "https://www.bilibili.com/video/BV1HW411B7W8/")
            self.assertEqual(self.sources[source_id]["supports"],
                             "B站稿件BV1HW411B7W8标注2018年1月3日投稿，现标题直接用“大力出奇迹”，现简介把稿件称为鬼畜并标注素材来自“大力哥”。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "采稿件页的标题与简介，投稿日不证明文字写入或初次站内使用，不能据此辨认剪辑画面、原声或弹幕。")
            self.assertEqual(self.refs[source_id]["claims"], ["platform_usage"])
            self.assertEqual(self.sources[source_id]["access_level"], "metadata")
        with self.subTest(source_id="early-src-dali-bili-repair-2020"):
            source_id = "early-src-dali-bili-repair-2020"
            self.assertEqual(self.sources[source_id]["url"], "https://www.bilibili.com/video/BV1Fk4y1R7b2/")
            self.assertEqual(self.sources[source_id]["supports"],
                             "标注2020年4月13日投稿的B站稿件，现题和简介都用“大力出奇迹”形容过度用力造成硬件损坏。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "这是作者标题和简介，不以此确认故障成因、视频细节或维修方法；投稿日不是标题和简介的历史版本。")
            self.assertEqual(self.refs[source_id]["claims"], ["platform_usage"])
            self.assertEqual(self.sources[source_id]["access_level"], "metadata")

    def test_positive_usage_is_read_in_actual_text(self):
        with self.subTest(source_id="early-src-dali-bili-comedy-2020"):
            source_id = "early-src-dali-bili-comedy-2020"
            self.assertEqual(self.sources[source_id]["url"], "https://www.bilibili.com/opus/356217943218756646")
            self.assertEqual(self.sources[source_id]["supports"],
                             "标注2020年2月15日的B站专栏在现存正文以“大力出奇迹”鼓励读者坚持努力，是脱离采访语境的积极用法。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "采专栏作者写下的表达，不视为电视剧角色对白、站内首发或对原采访内容的改写记录。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning","platform_usage"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")
        with self.subTest(source_id="early-src-dali-xinmin-sports-2025"):
            source_id = "early-src-dali-xinmin-sports-2025"
            self.assertEqual(self.sources[source_id]["url"], "https://paper.xinmin.cn/html/xmwb/2025-04-24/13/210261.html")
            self.assertEqual(self.sources[source_id]["supports"],
                             "2025年4月24日《新民晚报》第13版正文借“大力出奇迹”写乒乓球选手王励勤的球迷绰号，是体育赞叹语境的作者用例。")
            self.assertEqual(self.sources[source_id]["limitations"],
                             "报道日期不等于绰号或说法出现的时间；只引文章的使用方式，不据此认定其出自王励勤或乒乓球圈。")
            self.assertEqual(self.refs[source_id]["claims"], ["meaning"])
            self.assertEqual(self.sources[source_id]["access_level"], "full")

    def test_written_date_does_not_relabel_first_use_or_platform_role(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]), (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2013年12月18日中新网转载的《沈阳晚报》文字采访已记下“大力出奇迹”，报道写采访发生在前一日上午",
            "北方网2014年1月28日转载的后续采访回顾同名视频在2014年元旦走红",
            "B站标注2018年1月3日投稿的同名鬼畜稿件现简介列有“大力哥”素材",
            "B站2020年的现存文字把它用于反讽硬件损坏，也用来鼓励他人；2025年《新民晚报》还把它用于体育报道",
            "",
        ])
        self.assertEqual(self.entry["notes"],
                         "2013年12月18日是可查文字采访的刊载日；报道所称采访、视频流传和后续稿件各有时间。最初网络视频版本与更早独立用例仍待考。")
        self.assertEqual((self.entry["aliases"], self.entry["sensitivity"]), (["大力哥"], ["药物滥用背景"]))
        row = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-dali")
        self.assertEqual((row["entry_id"], row["status"], row["missing_full_claims"], row["date_precision"]),
                         ("early-dali", "partial", ["origin"], "unknown"))

    def test_retired_aggregator_is_not_orphaned_or_relicensed(self):
        ledger = json.loads((ROOT / "references" / "rights.json").read_text(encoding="utf-8"))
        rights = {row["source_id"]: row for row in ledger["sources"]}
        for mapping in (self.refs, self.sources, rights):
            self.assertNotIn("early-src-dali-meaning", mapping)
        self.assertEqual(len(self.refs), 6)
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                self.assertEqual(rights[source_id]["project_use"], "source-metadata-and-project-authored-claim-support")
                self.assertFalse(rights[source_id]["bundled_full_work"] or rights[source_id]["relicensed_by_project"])

class ExcavatorEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-excavator")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_dated_literal_and_parody_texts_are_distinct(self):
        saved = (
            ("early-src-excavator-chinanews-variant-2014", "https://www.chinanews.com/cj/2014/09-19/6607449.shtml", "full",
             "2014年9月19日的转载页在正文引作广告的是“挖掘机学校哪家强”，报道标题另写“上头条技术哪家强”。",
             "两句各有用途；报道所述早年广告历史不能用来判定“挖掘机技术哪家强”的广告版本或首播日。", ["meaning"]),
            ("early-src-excavator-chinanews-2014", "https://www.chinanews.com/cj/2014/09-22/6617530.shtml", "full",
             "2014年9月22日中新网的标题和正文均出现“挖掘机技术哪家强”，正文指出当时网上已有多种借用蓝翔的段子。",
             "9月22日是该报道可查的刊载日，不是广告首播、网络首帖或该句被写出的日期。", ["date"]),
            ("early-src-excavator-9game-2014", "https://www.9game.cn/szr/272378.html", "full",
             "2014年9月26日九游活动公告正文用“挖掘机技术哪家强”作游戏推广转折，并在喊话例句里加了“到底”。",
             "广告口号被借来引出游戏活动；不把公告正文当成游戏对白、玩家实际发言或原广告。", ["meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_rap_title_is_metadata_and_retro_advertising_is_separate(self):
        saved = (
            ("early-src-excavator-bili", "https://www.bilibili.com/video/BV1ix411K7eU/", "metadata",
             "B站稿件BV1ix411K7eU既有登记的投稿日为2014年9月30日，B站索引所见题名为“〖蓝翔RAP〗挖掘机技术哪家强？”。",
             "只使用索引题名与既有日期登记，投稿日不证明题名写入或站内首用，不能据此确认广告原音、视频内容或弹幕。", ["platform_usage"]),
            ("early-src-excavator-nandu-2014", "https://finance.sina.com.cn/chanjing/gsnews/20141010/055920499317.shtml", "full",
             "2014年10月10日新浪财经转载的《南方都市报》报道分处引述“高级技工哪里强”和“挖掘机技术哪家强”，并记载段子以“于是我们就要问了”接不相干的内容。",
             "较久的广告史在报道中对应“高级技工”说法，不给“挖掘机技术”词形断代；引述的网络段子不是直接核查的原帖。", ["meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_official_annual_list_reuses_registered_source_and_rights(self):
        sid = "early-src-2014-list"
        self.assertEqual(self.sources[sid]["url"], "https://www.cp.com.cn/Content/2014/12-19/1719339365.html")
        self.assertEqual(self.sources[sid]["supports"],
                         "2014年度名单包含我也是醉了、我读书少你别骗我、画面太美我不敢看等。“挖掘机技术哪家强”列入年度十大网络用语。")
        self.assertEqual(self.sources[sid]["limitations"], "只为年度出现提供依据，词源与B站专项传播需另证。")
        self.assertEqual(self.refs[sid]["claims"], ["date"])
        old = "early-src-2014-memes"
        self.assertNotIn(old, self.refs)
        self.assertEqual({e["id"] for e in self.entries if any(r["source_id"] == old for r in e["evidence"])},
                         {"early-also-drunk"})
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for source_id in ({old} | set(self.refs)):
            with self.subTest(source_id=source_id):
                registered = [right for right in rights if right["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

    def test_date_claim_uses_printed_article_not_advertising_or_rap(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2014年9月19日中新网转载的《新京报》文章区分了所引广告异文“挖掘机学校哪家强”和标题改写",
            "9月22日中新网标题及正文已用“挖掘机技术哪家强”记载网络段子，9月26日九游也在游戏活动公告正文借用了这句话",
            "B站登记于9月30日投稿的一条RAP稿件，索引题名含完整词形",
            "10月10日新浪财经转载的《南方都市报》另记较早的“高级技工”广告语和网上的转折写法",
            "12月19日“汉语盘点2014”把该句列入年度十大网络用语",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2014年是有文字记载和年榜收录的流行年份。9月22日是同期报道刊载日，12月19日是年榜发布日；广告原版首播、段子首帖和站内早期原始用例仍待考。")
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-excavator-chinanews-2014", "early-src-2014-list"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-excavator")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-excavator", "partial", ["origin", "platform_usage"], "unknown"))

    def test_annual_list_alone_supports_circulation_year_but_not_origin(self):
        from dataclasses import replace
        from atlas import _load_catalogue_snapshot
        only_year_list = dict(self.entry, evidence=[self.refs["early-src-2014-list"]])
        result = matrix(_snapshot=replace(_load_catalogue_snapshot(ROOT), entries=[only_year_list]))
        year = next(cell for cell in result["cells"] if (cell["year"], cell["category"]) == (2014, "guichu"))
        self.assertEqual(year["date_supported_entry_ids"], [])
        self.assertEqual(result["research_queue"][0]["missing_full_claims"], ["meaning", "origin", "platform_usage"])
        self.assertEqual(result["research_queue"][0]["date_precision"], "unknown")

class GachimuchiEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-gachimuchi")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_japanese_remixes_and_chinese_printed_wording_are_separate(self):
        saved = (
            ("early-src-gachimuchi-ascii-2009", "https://ascii.jp/elem/000/000/212/212608/",
             "ASCII.jp标2009年2月13日更新的采访报道回顾Niconico上比利·海灵顿相关视频被听成日语的字幕与混剪，当时已用“森の妖精”一类标签。",
             "报道所述2007年9月的上传不是已核实的首稿；日语空耳不是原台词，也不是中文“哲♂学”的出处。", ["meaning"]),
            ("early-src-gachimuchi-jpbeta-2012", "https://www.jpbeta.cc/2012/10/billy-herrington/",
             "JPbeta的来华活动预告把“哲♂学”写在中文标题和正文里；页面标2012年10月30日刊出、11月1日最后编辑。",
             "采已标有编辑日期的2012年页面，用于定位当年中文用法，不把发布日当作词形写入日，也不把预告当作实际演出记录。", ["date","meaning"]),
        )
        for sid, url, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_media_explanation_and_direct_bilibili_self_description_are_separate(self):
        saved = (
            ("early-src-gachimuchi-jiemian-2018", "https://www.jiemian.com/article/1973869.html",
             "2018年3月7日娱乐硬糖用“哲♂学”称比利·海灵顿相关二创，并把中文圈的配音和特效用于说明本土改编。",
             "是后来作者对文化脉络的解释，不用其中的词源说法推定中文称呼首创、具体传入路线或早期投稿。", ["meaning"]),
            ("early-src-gachimuchi-bili-essay-2018", "https://www.bilibili.com/read/cv275480/",
             "标注2018年3月8日的B站专栏现正文使用“哲♂学”和“哲♂学家”，作者以后一称呼自居，并区分真实演员与鬼畜角色。",
             "据作者写下的词形和自称记录社群用法；不把角色设定当真实人物事迹，也不据此判定早期站内首用或观众身份。", ["meaning","platform_usage"]),
        )
        for sid, url, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_only_dated_node_is_the_chinese_event_announcement_year(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "日本ASCII.jp一篇标2009年2月13日更新的文章报道Niconico对比利·海灵顿影像的日语空耳和混剪",
            "2012年JPbeta的来华活动预告在现有中文题文中使用“哲♂学”，页面另标同年的编辑日期",
            "2018年娱乐硬糖讨论中文鬼畜的配音和特效，B站同年的专栏作者用“哲♂学家”自称，并区分真实演员和鬼畜角色",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2012年是中文活动预告页面所标刊载和编辑的年份。中文词形首创、早期站内原帖和具体传入路线仍待考。")
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-gachimuchi-jpbeta-2012"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-gachimuchi")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-gachimuchi", "partial", ["origin"], "unknown"))

    def test_alias_and_sensitivity_stay_intact_and_orphan_snippets_are_retired(self):
        self.assertEqual(self.entry["aliases"], ["兄贵哲学"])
        self.assertEqual(self.entry["sensitivity"], ["成人来源", "性取向误判"])
        self.assertEqual(self.entry["relations"], ["extra-yajusenpai"])
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        retired = {"early-src-gachimuchi", "early-src-gachimuchi-bili"}
        self.assertFalse(retired & self.sources.keys())
        self.assertFalse(retired & {right["source_id"] for right in rights})
        for sid in self.refs:
            with self.subTest(source_id=sid):
                registered = [right for right in rights if right["source_id"] == sid]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class GepingEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-geping")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_2011_and_2020_platform_index_metadata_are_not_recording(self):
        saved = (
            ("early-src-geping-bili-fest-2011", "https://www.bilibili.com/video/BV1cx411w73m/", "snippet",
             "B站索引所见题名为“〖BILIBILI合作〗2011葛炮祭”，索引标注2011年10月2日投稿，简介片段称是多名作者参与的合作。",
             "标题、简介片段和投稿日来自索引，不用稿件发布时间确定标题写入、旧称首用、作品原声或B站官方主办身份。", ["platform_usage"]),
            ("early-src-geping-bili-join-2020", "https://www.bilibili.com/video/BV1Yy4y1S7H1/", "snippet",
             "B站索引所见该稿件标2020年12月8日投稿，标题用葛平自己的称呼“葛叔”向观众打招呼。",
             "只用索引保存的题名和投稿信息，不把它当作首次称呼、视频原话全文、所有旧作的认可或公开许可。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_2016_and_2020_accounts_are_not_original_publication(self):
        saved = (
            ("early-src-geping-gcores-2016", "https://www.gcores.com/articles/21495", "full",
             "2016年11月16日机核用户文章并列“葛炮”和“葛叔”，还举“知识”与“姿势”的音近改写说明鬼畜用法；文中把一段素材的网上传播追溯到2008年。",
             "文章回顾的2008年是转载/传播说法，不能定原录像拍摄日、最早恶搞视频或旧称造词过程。", ["meaning","origin"]),
            ("early-src-geping-2020", "https://k.sina.cn/article_5729156460_1557bfd6c02001aqt5.html?from=game&subch=ogame", "full",
             "2020年12月10日手谈姬的新浪刊文复述葛平自我介绍、讲到小朋友想学配音的录像内容，并报道葛平12月8日入驻B站后鼓励继续创作。",
             "文章所述2002年发布未与原节目或上传日志核对；鼓励创作不等于转授肖像、声音、原录像或他人二创的使用权。", ["meaning","origin"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                if sid == "early-src-geping-2020":
                    self.assertIn(supports, source["supports"])
                    self.assertEqual(source["limitations"], limits)
                else:
                    self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_bilibili_author_current_writing_is_scoped_platform_usage(self):
        saved = (
            ("early-src-geping-bili-opus-2024", "https://www.bilibili.com/opus/947912008269824000", "full",
             "标注2024年6月28日的B站动态现正文把早期调侃称呼“葛炮”和后来较尊敬的“葛叔”相对照。",
             "用作者现有正文验证用词，不把作者对他人动机、记忆中事件或平台时间线的判断当成当事人证言和首发证据。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_recording_and_first_edit_are_not_dated_by_later_posts(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2020年手谈姬的报道把素材指向葛平自我介绍、讲到小朋友想学配音的录像",
            "B站一条标为2011年10月2日投稿的索引题名用“葛炮祭”指多人合作",
            "2016年机核文章并列“葛炮”和“葛叔”，也写到网友将“知识”谐改为“姿势”",
            "B站2020年12月8日入驻稿件索引题名用“葛叔”自称，2024年一条站内动态的现有正文也区分两个称呼",
            "",
        ])
        self.assertEqual(self.entry["notes"], "报道对早期发布有2002年和2008年两种回顾，尚未对上原节目或最早上传记录；最早剪辑和“葛炮”成词仍待考。")
        self.assertEqual(self.entry["aliases"], ["葛叔", "葛炮"])
        self.assertEqual(self.entry["relations"], ["early-wuke"])
        self.assertFalse(any("date" in r["claims"] for r in self.refs.values()))
        matrix_data = matrix()
        for cell in matrix_data["cells"]:
            self.assertNotIn("early-geping", cell["date_supported_entry_ids"])
        queue = next(item for item in matrix_data["research_queue"] if item["entry_id"] == "early-geping")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-geping", "partial", [], "unknown"))

    def test_shared_sources_remain_registered_for_their_actual_consumers(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for sid, consumers in {
            "early-src-geping-source": {"early-geping"},
            "early-src-geping-2020": {"early-geping", "early-wuke"},
        }.items():
            with self.subTest(source_id=sid):
                self.assertIn(sid, self.sources)
                self.assertEqual({e["id"] for e in self.entries if any(r["source_id"] == sid for r in e["evidence"])},
                                 consumers)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                registered = [right for right in rights if right["source_id"] == sid]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class HebeiMondegreenEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-hebei")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_german_transcription_and_mondegreen_are_distinct(self):
        saved = (
            ("early-src-hebei-waterloo-2006", "https://dspacemainprd01.lib.uwaterloo.ca/server/api/core/bitstreams/e452673f-0a77-41f1-b170-8c898f54c463/content#page=69", "full",
             "Stefanie Krüger的2006年硕士论文在PDF第69页（印刷页码第61页）转写了电影《帝国的毁灭》中含“und doch habe ich allein”的德语对白，并解释角色是在强调自己独力取得以往的成果。",
             "论文逐字例示的是电影中的德语片段，不是中文译文、原声授权、真实历史发言或空耳起源。", ["origin"]),
            ("early-src-hebei-plum-2014", "https://plumz.me/archives/417/", "full",
             "标注2014年7月13日的中文博客正文已用“我到河北省来”作网友空耳例子，另列对应德语片段和自己的解释。",
             "日期只对应可查博客刊载，不是最初网友听写、原片对白形成或B站初次使用时间。", ["date","meaning"]),
            ("early-src-hebei-hujiang-2020", "https://www.hujiang.com/c/wx/p1304952/", "full",
             "沪江德语2020年5月21日的文章把德语片段“Und doch habe ich allein”与中文空耳对照，在语境中解释为强调只靠自己。",
             "说明德语片段与中文空耳不同，不从作者提到的演员口音推出空耳的唯一成因，也不作为原始中文字幕或词形首用记录。", ["meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_video_metadata_is_not_subtitle_or_first_use(self):
        saved = (
            ("early-src-hebei-youtube-2011", "https://www.youtube.com/watch?v=4kSvdSNTtJU", "snippet",
             "YouTube索引所见视频标2011年3月3日发布，所见标题含“我到河北省来”。",
             "只采索引题名和页面发布日期。发布日期不能确定标题当日已写有该短语，也不能确认片内字幕、原声、首发或二创传入路线。", ["meaning"]),
            ("early-src-hebei-bili-subtitles-2021", "https://www.bilibili.com/video/BV1uR4y1H7YU/", "metadata",
             "B站稿件BV1uR4y1H7YU标注2021年10月10日投稿，现标题使用“我到河北省来”，以中德字幕对照为题。",
             "读现有稿件题名和日期，不据此确定实际字幕、音轨、标题历史版本或B站最早使用。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_dated_node_is_blog_not_film_or_video_first_use(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "Stefanie Krüger的滑铁卢大学论文转写了《帝国的毁灭》中含“und doch habe ich allein”的德语对白，沪江德语用只靠自己来解释这段话",
            "YouTube索引收录标注于2011年3月3日发布、索引题名有完整词形的稿件；2014年7月13日的中文博客刊载页面则在正文把这句列作空耳",
            "极客公园的回顾另记它和葛平的石家庄素材拼接，2021年B站一则稿件现标题也用该词讨论中德字幕",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2014年7月13日是可查中文博客刊载日；索引所示的较早稿件发布日期与其题名写入时间分开。中文空耳首创、最早字幕和早期站内原始用例仍待考。")
        self.assertEqual(self.entry["aliases"], ["河北省来"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-hebei-plum-2014"})
        self.assertEqual({sid for sid, ref in self.refs.items() if "platform_usage" in ref["claims"]},
                         {"early-src-hebei-bili-subtitles-2021"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-hebei")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-hebei", "partial", ["platform_usage"], "unknown"))

    def test_shared_retrospective_only_supports_the_chinese_adaptation(self):
        sid = "early-src-guichu-history"
        self.assertEqual(self.refs[sid]["claims"], ["meaning"])
        self.assertEqual(self.refs[sid]["note"], "回顾文章记录空耳与葛平的石家庄素材拼接；这是报道所述的中文二创，不是德语字幕或站内初传。")
        self.assertEqual({e["id"] for e in self.entries if any(r["source_id"] == sid for r in e["evidence"])},
                         {"early-source-of-all", "early-downfall", "early-hebei", "early-love-circulation"})
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [right for right in rights if right["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class JiangnanEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-jiangnan-leather")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_street_reporting_and_later_photo_caption_are_distinct(self):
        self.assertEqual(self.sources["early-src-jiangnan-tv-2013"]["title"],
                         "广告真相 摊贩边哭边叫卖（原标题节录）")
        saved = (
            ("early-src-jiangnan-tv-2013", "https://www.people.com.cn/24hour/n/2013/1024/c25408-23316973.html", "full",
             "人民网2013年10月24日所载齐鲁网报道在走访摊点时记录了含“江南皮革厂倒闭了”的循环叫卖，并调查叫卖话术与售卖商品的关系。",
             "10月24日是转载页日期，证明当时已有叫卖用法，不是音频录制、首次播放、正式破产或私人情况的日期。", ["date","meaning"]),
            ("early-src-jiangnan", "https://www.thepaper.cn/newsDetail_forward_2382197", "full",
             "2018年8月27日澎湃新闻调查区分街头录音、2015年5月以PSY《Gentleman》配曲的改编和真实企业清算；其中2012年10月19日苏州广场的叫卖来自资料图说明。",
             "资料图只记录记者所述的现场播放，不能给录音第一版断代；调查中的企业事件不用于印证叫卖词或改编歌词的指控。", ["origin"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_reported_statement_and_bilibili_cover_are_distinct(self):
        saved = (
            ("early-src-jiangnan-qianjiang-2016", "https://zjnews.zjol.com.cn/zjnews/wznews/201602/t20160224_578227.shtml", "full",
             "2016年2月24日刊载的采访报道引述刘典说他于2015年5月制作配曲改编，报道还转引其前一日在微博澄清内容不实、删除视频并致歉的声明。",
             "依据当时采访报道和声明转述，不视为已读微博原帖，不认定准确的站内上传日、现存原稿或所借音乐的许可。", ["origin"]),
            ("early-src-jiangnan-bili-cover-2016", "https://www.bilibili.com/video/BV14s41197i9/", "snippet",
             "B站稿件BV14s41197i9索引所见标题包含“江南皮革厂倒闭了”，并标为“抒情版”，索引标注2016年2月22日投稿。",
             "只据检索题名和投稿日登记该二创线索；不能据此确认标题写入时间、曲调、歌词或把它当成2015年的原始改编。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_sales_comparison_is_commentary_not_real_merchandise(self):
        saved = (
            ("early-src-jiangnan-msale-2021", "https://gzdaily.dayoo.com/pc/html/2021-01/15/content_869_741350.htm", "full",
             "2021年1月15日《广州日报》评论用“江南皮革厂倒闭了”类比直播带货中的编排式叫卖，是对销售话术的引申用法。",
             "只采评论对该句的借用，不据此判断实际折扣、司法结果或有关企业和个人的事实。", ["meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_exact_date_is_street_coverage_and_bilibili_gap_remains(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2018年澎湃新闻调查所用资料图说明，记有2012年10月19日苏州广场播放街头叫卖",
            "2013年10月24日人民网所载齐鲁网报道在摊点记录到完整词形",
            "2016年《钱江晚报》报道引述刘典说他在2015年5月做了配曲改编，还转引他2016年2月23日澄清内容不实、删除并致歉的声明",
            "B站另有一条标2016年2月22日投稿、索引题名注明“抒情版”的稿件，和原改编分开",
            "之后《广州日报》曾借这句话评论编排式推销",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2013年10月24日是同期街头报道的转载日期。2012年的见闻、2015年制作月份及后来站内衍生稿件各有出处，叫卖原稿和2015年B站原帖仍待考。")
        self.assertEqual(self.entry["aliases"], ["江南皮革厂", "黄鹤体"])
        self.assertEqual(self.entry["sensitivity"], ["不实商业指控", "真人私生活传闻"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-jiangnan-tv-2013"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-jiangnan-leather")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-jiangnan-leather", "partial", ["platform_usage"], "unknown"))

    def test_old_unconsumed_secondhand_snippet_and_rights_are_retired_together(self):
        retired = "early-src-jiangnan-correction"
        self.assertNotIn(retired, self.sources)
        self.assertFalse(any(any(r["source_id"] == retired for r in e["evidence"]) for e in self.entries))
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertNotIn(retired, {right["source_id"] for right in rights})
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [right for right in rights if right["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class KimLaughEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-kim-laugh")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_domestic_film_release_and_chinese_forum_use_are_distinct(self):
        saved = (
            ("early-src-kim-cine21", "https://cine21.com/movie/info/?movie_id=19445",
             "韩国电影资料页列《Three Kims》在韩国于2007年2月8日公映，演职员栏明确把崔成国列为剑道馆金馆长，和另两位同姓馆长分开。",
             "这是电影公映及角色资料，不是笑脸作为中文表情包出现的时间，也不证明年内首张改图。", ["origin"]),
            ("early-src-kim-osu-2010", "https://osu.ppy.sh/community/forums/posts/516841",
             "osu! 论坛回帖516841标2010年8月26日14:28:01 UTC，楼中直接用“金馆长”回应前文把人脸贴到猫脸上的改图讨论。",
             "引用的是站外论坛回帖正文和所标时间；不需要转载图像，也不把它当作表情包首创、动作原片或B站首用。", ["date","meaning"]),
            ("early-src-kim-ivemusic-2010", "https://www.ivemusic.net/forum.php?mod=viewthread&tid=10479",
             "爱萌音乐论坛的资源汇总把“金馆长”列入作者所称的AcFun明星阵容，现有首楼标2010年9月14日最后编辑。",
             "不据2009年的主题开帖日、旧链接路径或链接文字确定单个作品上传日、原声音频或该词首见。", ["meaning"]),
        )
        for sid, url, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_game_fan_art_interview_and_bilibili_article_are_separate(self):
        saved = (
            ("early-src-kim", "https://www.gamersky.com/news/201111/184666.shtml",
             "游民星空2011年11月17日转发三国杀吧图文，把崔成国角色的夸张笑容称为改图素材，并展示玩家制作的“金馆长杀”。",
             "这是游戏论坛玩家制作的改图，不是《三国杀》官方实装、电影原片或B站投稿。", ["origin","meaning"]),
            ("early-src-kim-globaltimes-2016", "https://www.globaltimes.cn/content/964973.shtml",
             "2016年1月25日Global Times专访的记者叙述提到游戏对局后大笑的电影场景和将笑脸拼到熊猫身上的中文表情，演员则在问答中讨论自己看到这些表情的感受。",
             "电影场景描述属于记者导语，不是演员在问答中确认的逐帧出处；不采用导语的角色泛称或据采访推定图片使用许可。", ["origin","meaning"]),
            ("early-src-kim-bili-essay-2018", "https://www.bilibili.com/opus/70778990866958459",
             "标注2018年1月7日的B站专栏现正文直接用“金馆长”讲崔成国所演的剑道馆角色，把夸张笑脸列作网络表情。",
             "记录作者写下的站内用例，不采其中对流行数量的判断，不当作最早站内视频、原片内容或转授权。", ["meaning","platform_usage"]),
        )
        for sid, url, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_dated_meme_node_is_forum_reply_not_film_release_or_bilibili_first(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "韩国《씨네21》的资料页把崔成国列为剑道馆金馆长，并记电影在韩国于2007年2月8日公映",
            "2010年8月26日osu! 中文回帖已经用“金馆长”辨认笑脸改图，爱萌音乐的同年编辑帖也把该称呼列在其AcFun素材名单",
            "2011年游民星空转载三国杀吧玩家改图",
            "2016年Global Times专访的记者描述游戏对局后的角色大笑及熊猫改图，2018年一篇B站专栏现正文也以“金馆长”讲网络表情",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2010年8月26日是可查论坛用例的回帖日期；电影公映、笑脸截取和后续网络改图各是不同节点。最早表情图和早期B站原投稿仍待考。")
        self.assertEqual(self.entry["aliases"], ["金馆长的笑"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-kim-osu-2010"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-kim-laugh")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-kim-laugh", "partial", [], "unknown"))

    def test_source_rights_do_not_bundle_or_relicense_images_or_film(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [right for right in rights if right["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class WanglangEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-kongming-wanglang")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_episode_metadata_and_research_index_do_not_date_original_rendition(self):
        self.assertEqual(self.refs["early-src-wanglang-history"]["note"],
                         "2012年A站例见研究文章检索摘要，不是已核原稿。")
        saved = (
            ("early-src-wanglang-cctv-episode", "https://tv.cctv.com/2010/05/31/VIDE1355904509197793.shtml", "metadata",
             "央视网节目页把老版《三国演义》第69集列作《收姜维》，页面标2010年5月31日。",
             "只核节目集数、分集名称和网页日期；该网页日期不是首播日，也没有逐字核对画面或台词。", ["origin"]),
            ("early-src-wanglang-history", "https://media.people.com.cn/n1/2018/0918/c421458-30300451-2.html", "snippet",
             "《今传媒》文章的检索摘要称，AcFun一条题为《诸葛亮RAP2号》的投稿由“玩的是嘛”发于2012年8月28日，并将所取对话定位为老版《三国演义》第69集。",
             "只根据研究文章的检索摘要登记这条早期线索；不以此确定原投稿、首发平台、上传准确性或最早二创。", ["origin"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_reported_2014_bilibili_creation_and_tudou_upload_do_not_conflate(self):
        saved = (
            ("early-src-wanglang-blogweekly-2017", "https://www.sohu.com/a/130491942_173629", "full",
             "2017年3月27日搜狐刊载的《博客天下》采访把演员唐国强、董骥与1994版对话片段对应，并叙及受访创作者萌萌代2014年制作《孔明Rap杀 请君听我一言》。",
             "取采访报道的创作与取材线索，不将报道中的“首个”当完整平台档案，也不用2014年创作年份推定原帖日期。", ["origin","meaning"]),
            ("early-src-wanglang-acgx-2018", "https://www.jiemian.com/article/2343355.html", "full",
             "2018年7月28日ACGx的文章记载老湿于2014年7月把《诸葛亮骂死王朗的真相》投到土豆，用于说明这一影视素材的二创。",
             "2014年7月是报道所述的土豆节点，不能替代土豆原投稿、A站RAP或B站创作者的版本日期，也不从该文认证原剧逐字对白。", ["origin"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_official_event_window_differs_from_single_video_metadata(self):
        saved = (
            ("early-src-wanglang-bili-kichiku-2015", "https://www.bilibili.com/html/Kichiku.html", "full",
             "B站鬼畜大赏的获奖公示列出《〖司徒主唱〗~稻香~（来自朗朗的正能量）》和《〖诸葛亮&王朗〗三国rap-以父之名》，该届评分时间标为2015年7月10日至8月4日。",
             "评分窗口用来定位站内活动年份，不当作文案写入、参赛稿件上传日期、得奖名次或最早站内二创日期。", ["date","platform_usage","meaning"]),
            ("early-src-wanglang-bili-reversal-2015", "https://www.bilibili.com/video/BV1Zs411m7UC/", "metadata",
             "稿件BV1Zs411m7UC标2015年9月2日投稿，现标题把对辩改成王司徒骂退诸葛亮，简介自述为创作者自己的首次鬼畜。",
             "此处仅为题名与作者简介，不能据以核实际剪辑、上传时标题文本或把‘首次’扩为该题材首用。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_year_is_the_2015_event_not_first_play_or_competition_submissions(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "央视节目目录把老版《三国演义》第69集列作《收姜维》；《今传媒》检索摘要把2012年8月28日AcFun《诸葛亮RAP2号》的取材指向该集",
            "后来采访关联唐国强与董骥的对话，并记下萌萌代在2014年制作说唱稿；另有报道追述老湿于2014年7月投稿土豆的改编",
            "B站2015年鬼畜大赏的获奖公示列有相关角色歌曲和说唱，另有标同年9月投稿的现存稿件在标题中反转了双方角色",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2015年对应B站鬼畜大赏的活动年份。早期AcFun研究线索、采访所记2014年创作与投稿及随后参赛稿件分列；最早二创和几个早期原帖仍待考。")
        self.assertEqual(self.entry["relations"], ["early-shameless"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-wanglang-bili-kichiku-2015"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-kongming-wanglang")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-kongming-wanglang", "partial", [], "unknown"))

    def test_shared_feature_only_supports_this_entrys_meaning(self):
        sid = "early-src-jiemian-guichu"
        self.assertEqual(self.refs[sid]["claims"], ["meaning"])
        self.assertEqual({e["id"] for e in self.entries if any(r["source_id"] == sid for r in e["evidence"])},
                         {"early-jinkela", "early-ranranru", "early-kongming-wanglang", "early-shameless", "early-skate-shoes"})
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class KurokoSoundMadEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-kuroko")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_event_credit_and_ranking_time_are_separate_records(self):
        saved = (
            ("early-src-kuroko-sarashi-29", "https://otomad-sarashi.com/29th", "full",
             "第29届音MAD晒しイベント归档将《危険な黒子》登记在2010年12月18日20时54分，投稿者栏写“不知火”，并列有白井黑子及《某科学的超电磁炮》标签。",
             "这是活动归档中的Niconico投稿者及分类，不当作真实身份、唯一制作署名、具体配音片段或B站上传时刻。", ["origin","date"]),
            ("early-src-kuroko-nico-ranking", "https://w.atwiki.jp/onseimad/pages/364.html", "metadata",
             "音声MAD wiki的2010年12月月榜现页标2011年2月20日更新，列《危険な黒子》、编号sm13060333及2010年12月18日20时54分50秒的投稿时间。",
             "页面更新日期与榜单统计月份及视频投稿时间各有含义；只登记榜单中的投稿元数据，不由名次或标题证明作品内容、作者或权利。", ["origin"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_animation_cast_and_bilibili_uploader_are_not_author_credit(self):
        saved = (
            ("early-src-kuroko-railgun-cast", "https://toaru-project.com/railgun/news/index01080000.html", "full",
             "动画官网的OVA制作公告在声优表中把白井黑子与新井里美对应。",
             "公告核对的是动画中的角色及配音归属，不确定二创逐条音频所取的集数、电视版或OVA，也不确认MAD作者。", ["meaning"]),
            ("early-src-kuroko", "https://www.bilibili.com/video/BV1Bx411c7hB/", "metadata",
             "B站稿件BV1Bx411c7hB既有登记列上传者冴羽獠、2010年12月18日投稿和“入站必刷”标识；简介标注Niconico编号sm13060333。",
             "依题名、简介和投稿元数据区分站内上传者与日方投稿署名；没有用两站显示日期推算相隔时间，也不据此核定原片或完整权利。", ["platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_posting_date_does_not_prove_original_version_or_all_credits(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2010-12-18", "exact", "imported"))
        self.assertEqual(origin["summary"].split("。"), [
            "日方第29届音MAD晒しイベント归档将《危険な黒子》列于2010年12月18日20时54分，投稿者栏写“不知火”",
            "2010年12月音MAD月榜给出了同名稿件的Niconico编号sm13060333和更细的投稿时间，榜单页面另标2011年2月更新",
            "B站既有元数据把冴羽獠列为中文题名版本的上传者，标于2010年12月18日投稿；简介注明同一编号",
            "动画官网的声优表把白井黑子对应到新井里美",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2010年12月18日对应日方活动归档所记投稿。日文投稿署名与B站上传者有各自出处，最早版本、完整制作分工及逐条音源出处仍待考。")
        self.assertEqual(self.entry["aliases"], ["危险黑子"])
        self.assertEqual(self.entry["relations"], ["early-site-treasure"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-kuroko-sarashi-29"})
        self.assertEqual({sid for sid, ref in self.refs.items() if "platform_usage" in ref["claims"]},
                         {"early-src-kuroko"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-kuroko")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-kuroko", "partial", ["platform_usage"], "exact"))

    def test_used_kuroko_sources_keep_their_claims_and_link_only_rights(self):
        sid = "early-src-bili-17"
        self.assertNotIn(sid, self.refs)
        self.assertFalse(any(r["source_id"] == sid for e in self.entries for r in e["evidence"]))
        self.assertNotIn(sid, self.sources)
        self.assertEqual(self.refs["early-src-kuroko-materials"]["claims"], ["meaning"])
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertNotIn(sid, {r["source_id"] for r in rights})
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class LiangFeifanEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-liang-feifan")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_earlier_fan_transcription_differs_from_episode_story_and_reprise(self):
        saved = (
            ("early-src-liangfeifan-fan-blog-2010", "https://miragemaster.blogspot.com/2010/11/blog-post_22.html", "full",
             "标注2010年11月22日的观众博客以“食屎啦~梁非凡”写出刘醒所说、对梁非凡发出的指责。",
             "这是观众当年写下的字形异文，不是TVB提供的字幕或剪辑；博客发表日期不是分集播出日或该说法首见时间。", ["date","origin","meaning"]),
            ("early-src-liangfeifan-myv-episode", "https://www.myvideo.net.tw/details/0/221840", "full",
             "MyVideo的第6集节目简介标剧集年份2010，正文写梁非凡质问刘醒请假一事，刘醒随后辞职。",
             "简介提供集数与剧情对照，不含原粤语逐字台词，标示的剧集年份不是该集的首播日期。", ["date","origin"]),
            ("early-src-liangfeifan-tvb-reprise-2026", "https://news.tvb.com/tc/1151340-%E9%BB%8E%E8%80%80%E7%A5%A5%E5%8A%89%E9%86%92%E4%B8%8A%E8%BA%AB%E9%82%84%E5%8E%9F%E5%B7%BE%E5%B9%97%E5%90%8D%E5%A0%B4%E9%9D%A2%E9%BA%A5%E9%95%B7%E9%9D%92%E5%8D%B3%E5%90%9E1%E7%89%A9%E9%9C%87%E9%A9%9A%E7%B6%B2%E6%B0%91", "full",
             "无线新闻2026年2月19日的报道区分了原剧中黎耀祥饰演的刘醒斥责梁非凡和两位演员的后期重演；重演把关键词改成“吔紙”。",
             "重演的写法与拍摄时间不能替代2010年电视剧台词；只引用报道对角色、原场景与再演的区分。", ["origin","meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_bilibili_title_and_author_transcription_are_different_evidence(self):
        saved = (
            ("early-src-liangfeifan-bili", "https://www.bilibili.com/video/BV1Ys411f7Ar/", "metadata",
             "B站稿件BV1Ys411f7Ar既有登记的投稿日期为2013年8月17日，题名写作“【梁非凡】吔屎之王”。",
             "题目是改编称呼，不是完整的六字原句。只采既有题名和投稿元数据，投稿时间也不是标题写入、音轨形成或站内首用时间。", ["platform_usage"]),
            ("early-src-liangfeifan-bili-essay-2018", "https://www.bilibili.com/opus/154535225415340638", "full",
             "标注2018年8月21日的B站专栏在题名及正文使用“吔屎啦，梁非凡”，作者把它联系到第六集刘醒向梁非凡说话的场面。",
             "作为作者现有用法和角色说明，不把其标点、语气字和转写认作节目官方字幕，也不据此确定站内首次出现。", ["meaning","platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_date_is_the_programme_and_attested_early_variant_year(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "MyVideo的分集简介把刘醒因请假与梁非凡争执放在第6集，标剧集年份为2010年",
            "同年11月22日观众博客在对话记录中写“食屎啦~梁非凡”",
            "B站一则标为2013年8月17日投稿的既有题名写“吔屎之王”，2018年另一篇现存专栏则直接写了完整称呼",
            "无线新闻2026年的报道另有两位演员的变体重演，该版本用的是“吔紙”",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2010年指剧集标注年份及同年观众对话记录。早期字幕原版、完整词形首写和最早站内剪辑仍待考。")
        self.assertEqual(self.entry["aliases"], ["吔屎啦梁非凡"])
        self.assertEqual(self.entry["sensitivity"], ["粗俗辱骂"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-liangfeifan-fan-blog-2010", "early-src-liangfeifan-myv-episode"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-liang-feifan")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-liang-feifan", "partial", [], "unknown"))

    def test_old_yahoo_snippet_is_replaced_without_copying_dialogue_or_relicensing(self):
        retired = "early-src-liangfeifan"
        self.assertNotIn(retired, self.sources)
        self.assertFalse(any(any(r["source_id"] == retired for r in e["evidence"]) for e in self.entries))
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertNotIn(retired, {r["source_id"] for r in rights})
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class RecitationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in entries if item["id"] == "early-recitation")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_recording_preview_chinese_reporting_and_remix_metadata_are_distinct(self):
        saved = (
            ("early-src-liangyifeng-programme-2010", "https://michaelsirhk.wordpress.com/2010/02/07/%E7%AC%AC-61-%E5%B1%86%E9%A6%99%E6%B8%AF%E5%AD%B8%E6%A0%A1%E6%9C%97%E8%AA%A6%E7%AF%80%E5%84%AA%E5%8B%9D%E8%80%85%E8%A1%A8%E6%BC%94-%E4%B8%AD%E6%96%87%E7%AF%80%E7%9B%AE%E9%A0%90%E5%91%8A-1/", "full",
             "2010年2月7日的博客转载第61届香港学校朗诵节优胜者节目预告，列梁逸峰与两首作品，称该场演出于1月17日录制并拟在之后播出。",
             "录像日由当时节目预告转录，不是初赛日期、确切首播日、后来网传剪辑的制作日或当时原话全文。", ["origin"]),
            ("early-src-liangyifeng-bili", "https://www.bilibili.com/video/BV1Ss411o7vY/", "metadata",
             "B站稿件BV1Ss411o7vY既有记录标2014年1月7日投稿，上传者为吃素的狮子；题名标《红日》，简介登记关联素材av898993。",
             "只采既有标题、作者、日期与素材说明，不据此确认录制原片、实际音轨或所借音乐和影像的授权。", ["platform_usage"]),
            ("early-src-liangyifeng", "https://news.cntv.cn/2014/01/09/ARTI1389232163914946.shtml", "full",
             "2014年1月9日央视网转载的《扬子晚报》报道第61届朗诵节演出及两首作品，间接转述梁逸峰谈自己特别的朗诵技巧，也记载《红日》混音流传。",
             "1月9日是转载报道日期；正文的间接转述并非原声逐字引语，也不把报道所写的流行或改编时间当作演出录制日。", ["date","origin","meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_early_template_and_current_bilibili_prose_are_direct_use(self):
        saved = (
            ("early-src-liangyifeng-17173-2014", "https://news.17173.com/content/2014-02-18/20140218112014218_1.shtml", "full",
             "17173在2014年2月18日的游戏推广稿将标题改成“我有特别的竞技技巧”，开头直接以“特别的朗诵技巧”引出这样的替换。",
             "这是已写出的句式改用，不意味着梁逸峰代言游戏，也不证明谁先替换该句式。", ["meaning"]),
            ("early-src-liangyifeng-bili-game-2019", "https://www.bilibili.com/opus/281618467274514923", "full",
             "标注2019年7月29日的B站专栏现正文第12条用“我有特别的朗诵技巧”介绍其在游戏剧情中的借用，并把它联系到朗诵表演后的说明。",
             "只确认作者现有正文和所作归因；不把专栏当成游戏官方台词校对、朗诵原声转录或B站首用。", ["meaning","platform_usage"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                actual_supports = source["supports"]
                if sid == "early-src-liangyifeng-bili-game-2019":
                    actual_supports = actual_supports.split("。", 1)[0] + "。"
                self.assertEqual((actual_supports, source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_history_indexes_written_reporting_not_earliest_use_or_original_broadcast(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2010年2月7日的同期博客转载第61届香港学校朗诵节优胜者节目预告，列梁逸峰朗诵的两首作品，并记1月17日录制",
            "B站既有登记记录吃素的狮子2014年1月7日投稿《红日》相关改编",
            "1月9日央视网转载《扬子晚报》，以转述记下他的技巧说明及网友混音",
            "2月18日17173把句式换成“我有特别的竞技技巧”，2019年B站一篇现存专栏也以完整词形解释另一个作品的梗",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2014年1月9日是同期媒体转载刊日，2010年节目预告另记演出录制。原广播完整录像、逐字引语与最早转发仍待考。")
        self.assertEqual(self.entry["sensitivity"], ["真人嘲讽"])
        self.assertEqual(self.entry["aliases"], ["特别的朗诵技巧"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-liangyifeng"})
        queue = next(item for item in matrix()["research_queue"] if item["entry_id"] == "early-recitation")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-recitation", "partial", [], "unknown"))

    def test_source_title_excerpt_stays_neutral_and_rights_stay_unmodified(self):
        sid = "early-src-liangyifeng-bili"
        self.assertEqual(self.sources[sid]["title"], "【红日】梁逸峰你朗诵（原标题节录）")
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class ShuzoEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-shuzo")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_japanese_early_reports_posts_and_genre_tags_are_distinct(self):
        saved = (
            ("early-src-shuzo-report", "https://www.j-cast.com/2009/10/26052562.html?p=all", "full",
             "J-CAST于2009年10月26日报道，松冈修造官网上由本人出镜的应援视频被用来制作MAD，并把走红追溯到2008年初；文章也转述了他对网上部分二创的回应。",
             "2008年初是报道所述的流行阶段，不是第一条视频或应援素材制作时间；关于部分作品的回应不是对外转授。", ["date","origin","meaning"]),
            ("early-src-shuzo-nico-ranking-2008", "https://w.atwiki.jp/onseimad/pages/124.html", "metadata",
             "2008年9月音MAD月榜列出《Hot knows... 〖松岡修造×God knows...〗》编号sm4660488及9月18日5时18分22秒的投稿记录；榜单现页标同年10月12日更新。",
             "榜单中的日期不是当时所有作品的最早时间，也不据标题和排行确认原音、创作者或所有音轨。", ["origin"]),
            ("early-src-shuzo-sarashi-6", "https://otomad-sarashi.com/6th", "full",
             "活动归档的2009年1月4日两条目，题名分别含“ポジティブ1969”“修造楽団”，均列有“東方熱血漢”标签；题名或相邻标签标出对应东方音乐或游戏。",
             "归档支持现有作品分类及投稿日，不证明标签写入当日、分类名首创、音乐实际混入位置或授权。", ["origin","meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_repost_metadata_and_authored_honorific_are_distinct(self):
        saved = (
            ("early-src-shuzo-bili", "https://www.bilibili.com/video/BV1cx411F7bM/", "metadata",
             "B站稿件BV1cx411F7bM的索引显示2012年6月15日22时21分投稿；现简介写搬运自述、Niconico编号sm18096975和“导师”。",
             "只采索引的题名、投稿时间和现简介；稿件时间不用于确定日方原稿时间，也不把上传者等同该MAD原作者。", ["platform_usage"]),
            ("early-src-shuzo-bili-essay-2018", "https://www.bilibili.com/opus/136206564148176903", "full",
             "标注2018年7月3日的B站专栏用“导师”指松冈修造，在现正文区分其现实中的应援活动和网络二创形象。",
             "只确认作者正文的称呼和区分；不采作者关于首个作品、播放排行、未查证人物关系或版权的说法。", ["platform_usage","meaning"]),
        )
        for sid, url, level, supports, limits, claims in saved:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_2008_is_nico_diffusion_not_first_bilibili_or_first_speech(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2009年J-CAST报道记其官网应援视频的观众剪辑在2008年初开始受到关注",
            "2008年9月音MAD月榜记有《Hot knows...》，日方2009年的活动归档也把结合东方音乐的作品列入“東方熱血漢”",
            "B站索引标注《BELIEVE!!》于2012年6月15日投稿，现简介为搬运自述并列出Niconico编号",
            "页面标注2018年7月3日的B站专栏现文用“导师”称呼松冈修造，区分真人应援和二创形象",
            "",
        ])
        self.assertEqual(self.entry["notes"], "2008年对应日方媒体所述的早期传播年份和该年月榜所记作品，不是原讲话首发。具体搬运稿的投稿时间来自索引；这类作品进入B站的最早路径、原应援视频与逐条混剪分工仍待考。")
        self.assertEqual(self.entry["aliases"], ["松岡修造", "修造导师"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-shuzo-report"})
        result = matrix()
        self.assertFalse(any("early-shuzo" in cell["date_supported_entry_ids"] for cell in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-shuzo")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-shuzo", "partial", [], "unknown"))

    def test_old_exclusive_snippet_and_rights_are_retired_without_copying_assets(self):
        retired = "early-src-shuzo-community"
        self.assertNotIn(retired, self.sources)
        self.assertFalse(any(any(r["source_id"] == retired for r in e["evidence"]) for e in self.entries))
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertNotIn(retired, {r["source_id"] for r in rights})
        for source_id in self.refs:
            with self.subTest(source_id=source_id):
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class WukeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-wuke")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_transcription_retrospective_and_post_metadata_keep_exact_source_scope(self):
        rows = (
            ("early-src-wuke-vocawiki", "https://ivocaloid.com/wiki/jinriki_vocaloid_geping.html", "full",
             "VocaWIKI的“葛平音源素材”章节转录葛平自我介绍，其中一段讲述学配音的故事并出现“吴克”一名；现页显示最后更改于2013年5月5日16时23分。",
             "这是社区文本与整页末次修改时间，不是该句写入日期、原录像发布日期或身份资料。", ["origin"]),
            ("early-src-wuke-bbji", "https://www.sohu.com/a/437313962_120052689", "full",
             "2020年12月9日署名加盐的文章把“吴克”与葛平二创中的光头形象联系起来，并把《我哥是吴克》列为早期B站作品，给出av1013。",
             "作品题名和编号是文章回顾，未据原投稿核对早期上线日期、作者与实际素材。", ["origin","meaning"]),
            ("early-src-wuke-bili-2015", "https://www.bilibili.com/video/BV12s4119789/", "metadata",
             "BV12s4119789稿件页标有2015年12月20日20时23分04秒，现题为《倒放葛平鬼畜素材原版之吴克》。",
             "投稿时间只属于这份倒放稿件；“原版”是现标题文字，不是对原片、题名写入时间、声音或弹幕的核定。", ["platform_usage"]),
            ("early-src-wuke-bili-2021", "https://www.bilibili.com/video/BV1b64y187Ee/", "metadata",
             "BV1b64y187Ee稿件页标有2021年10月2日，现题以“我叫吴克”标示鬼畜二创，现简介另列所用原曲。",
             "只采投稿页题名、日期和简介；二创标题不作为原录像逐字对白，曲目署名不作为转载许可。", ["platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {"early-src-geping-2020"})
        for sid, url, level, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, level))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)
        shared = self.sources["early-src-geping-2020"]
        self.assertEqual(shared["access_level"], "full")
        self.assertIn("同一段转述还写出故事里的名字“吴克”。", shared["supports"])
        self.assertEqual(self.refs[shared["id"]]["claims"], ["origin"])
        self.assertEqual(self.refs[shared["id"]]["note"],
                         "手谈姬转述，葛平的自我介绍在讲述学配音的经历时提到“吴克”；这是对录像的后见报道。")

    def test_origin_named_persona_and_current_post_metadata_are_not_interchangeable(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "VocaWIKI的葛平资料页标注末次修改于2013年5月5日，其中转录的自我介绍提到“吴克”",
            "手谈姬报道也把该名字归于葛平讲述学配音的故事",
            "2020年BB姬把《我哥是吴克》列入B站早期二创，稿号来自回顾",
            "B站分别标于2015年和2021年的两份投稿，其现标题以“吴克”标示倒放素材和鬼畜作品",
            "",
        ])
        self.assertEqual(self.entry["meaning"], "葛平讲述学配音故事时提到的名字。葛平鬼畜中的“吴克”也成了网友用于联想光头形象的称呼。")
        self.assertEqual(self.entry["notes"], "现存社区转录与新闻回顾保存了故事、用语和部分作品线索；原录像首发时间、B站早期原稿及称呼第一次引申的时间仍待考。站内两份稿件的发布日期与现行题名分开。")
        self.assertEqual(self.entry["aliases"], ["光头吴克", "小光头"])
        self.assertEqual(self.entry["relations"], ["early-geping"])

    def test_metadata_does_not_satisfy_full_bilibili_usage_or_an_origin_date(self):
        result = matrix()
        self.assertFalse(any("early-wuke" in cell["date_supported_entry_ids"] for cell in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-wuke")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-wuke", "partial", ["platform_usage"], "unknown"))

    def test_shared_source_and_rights_follow_the_remaining_consumer(self):
        old = "early-src-geping-column"
        users = {e["id"] for e in self.entries if any(r["source_id"] == old for r in e["evidence"])}
        self.assertTrue(users <= {"early-geping"})
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertEqual(old in self.sources, bool(users))
        self.assertEqual(any(r["source_id"] == old for r in rights), bool(users))
        ids = set(self.refs) | ({old} if users else set())
        for source_id in ids:
            with self.subTest(source_id=source_id):
                self.assertIn(source_id, self.sources)
                registered = [r for r in rights if r["source_id"] == source_id]
                self.assertEqual(len(registered), 1)
                self.assertFalse(registered[0]["relicensed_by_project"])
                self.assertFalse(registered[0]["bundled_full_work"])

class ZhangQuandanEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-zhang-quandan")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_reprint_memory_study_and_bilibili_records_keep_their_evidence_scope(self):
        rows = (
            ("early-src-zhangquandan", "https://www.rmzxw.com.cn/c/2014-10-30/400057.shtml?n2m=1", "full",
             "人民政协网2014年10月30日刊载的报道把“张全蛋”置于《暴走大事件》的虚构质检员情境，明确“富土康”是虚拟工厂，并记录“富土康质检小王子”的称呼与夹杂英语的表演。",
             "这是节目在2014年的同期传播报道；文中的表演、评论与产品调侃不作企业用工或质量事实。", ["meaning","origin"]),
            ("early-src-zhangquandan-self-2016", "https://www.bohaishibei.com/post/22571/", "full",
             "博海拾贝2016年10月9日刊载一篇署名张全蛋的第一人称文章，作者回忆2014年10月第一次以流水线工人人设亮相，并将本人工作与戏中质检员区分。",
             "页上日期属于文章刊载；2014年10月是作者回忆中的演出阶段，不是某一集的已核首播日期。", ["origin","meaning","date"]),
            ("early-src-zhangquandan-study-2018", "https://www.cul-studies.com/Uploads/image/20190319/20190319214801_78518.pdf#page=14", "full",
             "2018年夏季刊文章前言将《暴走大事件第三季》的“流水线专题”作为仿纪实喜剧分析；PDF第14页（印刷第14页）注1所列出处是2014年优酷《暴走大事件第三季第16集》。",
             "论文回溯角色表演与参考稿件，不作节目精确首播、首次露脸或企业生产的原始记录。", ["origin","meaning"]),
            ("early-src-zhangquandan-bili-2015", "https://www.bilibili.com/list/ml76376936?bvid=BV1Gx411A7ei&oid=1957774", "metadata",
             "BV1Gx411A7ei合集页标投稿于2015年2月4日14时09分03秒，现有分集列表列出“张全蛋”。",
             "投稿时间属于整个合集；现存分集表可后续改动，不据它确定该分集添加日、原节目来源或原片授权。", ["platform_usage"]),
            ("early-src-zhangquandan-bili-anniv-2021", "https://www.bilibili.com/video/BV1qb4y1C7SQ/", "metadata",
             "哔哩哔哩UP主服务中心标于2021年6月24日的稿件，现题及简介把“张全蛋”列入十二周年故事会的UP主名单。",
             "只采该稿件的标题、简介和页面时间；平台活动名单不是2014年首发记录，也不证明直播实际发言或着装。", ["platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_2014_dates_the_recalled_character_debut_and_not_an_exact_premiere(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2014", "year", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "人民政协网2014年10月30日的转载已介绍“富土康质检小王子”，并说明质检员和工厂为节目设定",
            "署名张全蛋的2016年文章回忆，自己于2014年10月第一次以流水线工人人设亮相",
            "2018年孙静的文章将“流水线专题”定位到2014年优酷版《暴走大事件第三季第16集》",
            "B站投稿时间标为2015年2月4日的合集现有“张全蛋”分集，2021年B站十二周年的官方故事会稿件也使用这一名字",
            "",
        ])
        self.assertEqual(self.entry["meaning"], "《暴走大事件》虚构的“富土康”流水线质检员角色。用方言口音和夹杂英语的表演做消费与生产题材的喜剧吐槽，也被称为“质检小王子”。")
        self.assertEqual(self.entry["notes"], "起源年份对应表演者所回忆的角色亮相，2014年10月已有同期报道记录其传播。原节目精确首播及B站早期独立投稿时间仍待考，合集分集表不能反推角色条目的添加时间。节目中的测试与企业说法属于表演。")
        self.assertEqual(self.entry["aliases"], ["富土康质检员", "质检小王子"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-zhangquandan-self-2016"})

    def test_metadata_cannot_become_full_early_platform_or_exact_date(self):
        result = matrix()
        linked = [c for c in result["cells"] if "early-zhang-quandan" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in linked], [(2014, "guichu")])
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-zhang-quandan")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-zhang-quandan", "partial", ["platform_usage"], "year"))

    def test_link_only_sources_keep_the_fictional_role_and_rights(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])
        self.assertIn("企业事实误归因", self.entry["sensitivity"])

class AmotEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "extra-amot")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_source_contexts_separate_term_and_derivative_dates(self):
        rows = (
            ("extra-src-amot-forum-2008", "https://mimizun.com/log/2ch/streaming/1217025641/", "full",
             "2ちゃんねる旧讨论串存档第864楼标2008年7月29日22时20分21秒，把“必須アモト酸”列为视频检索标签；第988楼还转列下一讨论串题名。",
             "楼层时刻是存档所示回帖时间；不据同页其他发言推定写入Niconico标签的时刻、命名者或任何人身份。", ["origin"]),
            ("extra-src-amot-nicoten-2008", "https://w.atwiki.jp/nicoten/pages/353.html", "full",
             "旧版社区辞典词条把“必須アモト酸”解释为关联エア本视频的标签，例列sm3860523，现页标末次更新于2008年9月30日21时33分。",
             "这是词条末次更新标记；戏仿用语不是真实化学信息，词条不能定位标签最早添加时间。", ["meaning","origin"]),
            ("extra-src-amot-kimu-2016", "https://kimu3.net/20160910/5050", "full",
             "页面标注2016年9月10日及2018年1月8日。“頭がパーンとは？”一节回顾一件MAD标作2007年11月30日投稿；另段将“必須アモト酸”的读音联系到“ひさもとさん”。",
             "2007年日期属于文中的前身作品回顾；用语的历史用例另见2008年论坛，未定位标签首次写入时间。", ["meaning","origin"]),
            ("extra-src-amot-wiki", "https://w.atwiki.jp/onseimad/pages/303.html", "full",
             "音声MAD wiki把“必須アモト酸”列作标签，并明确エア本MAD不等同于创价MAD，相关素材范围包括无创价关系者。",
             "这套分类属于社区记述，不是宗教组织声明，也不能用来认定音MAD所涉人物的宗教归属。", ["meaning"]),
            ("extra-src-amot-bili-guide", "https://www.bilibili.com/opus/597604610023808368", "full",
             "B站专栏现正文有“エア本与必須アモト酸”一节，将后者作为视频圈的日语称呼来解释；页面标2024年7月30日编辑。",
             "题名中的“投稿祭'21”指文章所对应的活动，现文释义和2024年编辑标记分别登记。", ["meaning","platform_usage"]),
            ("extra-src-amot-bili-video", "https://www.bilibili.com/video/BV1Sv411L74W/", "metadata",
             "B站BV1Sv411L74W稿件页标2021年4月29日投稿，现标题含“必須アモト酸”，简介给出Niconico编号sm2295042并将它指为词源。",
             "这里仅确认上传方的现题、简介和稿件时间；不能据引用编号判定日方原稿年代、词语首用、原片画面或转载授权。", ["platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_earlier_japanese_use_does_not_set_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"].split("。"), [
            "2016年日文文章在解说前身作品时将其中一件MAD的投稿时间记为2007年11月30日",
            "2008年7月29日的日语论坛回帖已经把完整的“必須アモト酸”列为检索标签，同年9月标记更新的旧社区辞典也作标签解释",
            "B站标于2021年4月29日的投稿现简介指向日本稿号sm2295042，站内专栏现文也直接使用该词，页面另标2024年7月30日编辑",
            "",
        ])
        self.assertEqual(self.entry["meaning"], "日本音MAD社群对一类使用久本雅美相关影像及衍生素材的作品标签。词形戏仿“必須アミノ酸”，读音也与日语称呼“ひさもとさん”相近。“エア本”和“创价MAD”有重合的素材范围，不完全同义。")
        self.assertEqual(self.entry["notes"], "2007年是文章所称前身作品的投稿日期，2008年论坛正文记录了标签用例；B站稿件的编号引用和专栏编辑时间另记。日本首作与定名时间、B站首传仍待考；音MAD标签不能用来认定现实人物的宗教归属。")
        self.assertEqual(self.entry["tags"], ["头破七分", "创价MAD", "创价学会鬼畜", "久本雅美鬼畜", "エア本"])
        self.assertFalse(any("date" in r["claims"] for r in self.refs.values()))
        result = matrix()
        self.assertFalse(any("extra-amot" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "extra-amot")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-amot", "partial", [], "unknown"))

    def test_only_authored_column_counts_as_full_platform_text(self):
        actual = {s for s, r in self.refs.items()
                  if "platform_usage" in r["claims"] and self.sources[s]["access_level"] == "full"}
        self.assertEqual(actual, {"extra-src-amot-bili-guide"})
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])
        self.assertEqual(self.entry["sensitivity"], ["宗教语境", "真人素材再归因", "群体污名化"])

class BadAppleEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-bad-apple")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_source_scope_distinguishes_the_music_pv_repost_and_technical_versions(self):
        rows = (
            ("early-src-badapple-zun-soundtrack", "https://www6.big.or.jp/~zun/html/mcdtop.html", "metadata",
             "上海アリス幻樂団把该盘标为《東方幻想郷 ～ Lotus Land Story》原声，在第7轨列“Bad Apple!!”，并给出ZUN的作曲／编曲署名。",
             "这是游戏原声的曲目登记，不是游戏原版发行时间、有人声的改编或黑白PV。", ["origin"]),
            ("early-src-badapple-alst-label", "https://alst.net/arcd0061/", "metadata",
             "Alstroemeria Records的ARCD0061曲目表把“Bad Apple!! feat.nomico”对应到《東方幻想郷》原曲，并注明收录自ARCD0018《Lovelight》。",
             "该页是后发选集的官方曲目回溯；其发行时间不是《Lovelight》首发或PV投稿日。", ["origin"]),
            ("early-src-badapple-lovelight-catalog", "https://gensokyoradio.net/music/album/10103/", "metadata",
             "Gensokyo Radio的专辑目录把《Lovelight》发行标为2007年5月20日，并列该曲的编曲Masayoshi Minoshima、演唱nomico、作词Haruka。",
             "这是唱片目录资料，不把日期或人员署名归给游戏原曲、分镜或PV。", ["origin"]),
            ("early-src-badapple-deim-2010", "https://db-event.jpn.org/deim2010/proceedings/files/C3-5.pdf#page=5", "full",
             "DEIM 2010研究表3分列分镜征集稿nm3601701（2008年6月8日）与影绘PV sm8628149（2009年10月27日）的题名和投稿日期。",
             "表中日期属于两条Niconico投稿；论文的实验排名不是B站排名或首创证明，不据此认定原PV每个角色的制作分工。", ["origin"]),
            ("early-src-badapple-bili-2009", "https://www.bilibili.com/list/ml3207206343?bvid=BV1xx411c79H&oid=706", "metadata",
             "B站av706（BV1xx411c79H）的既有索引题名指影绘PV，所标投稿日为2009年10月31日；索引所见简介引用sm8628149，另记2011年9月25日追记。",
             "只登记既有索引题名、投稿日期和所见简介；原始题名、简介的写入日期及中国最早上传各为独立问题。", ["platform_usage"]),
            ("early-src-badapple-bili-essay-2019", "https://www.bilibili.com/opus/314819427761127264", "full",
             "标于2019年10月27日的B站作者正文直接使用“Bad Apple!! PV”，区分《Lovelight》的nomico演唱版、Mμ的早期分镜和后来署あにら投稿的影绘PV，并写出日本稿号和av706。",
             "这是B站专栏作者的回顾正文；不采其中榜单、完整歌词、独家首创或所有二创授权的推论。", ["meaning","platform_usage"]),
            ("early-src-badapple-simpleavr-2010", "https://simpleavr.github.io/old_projects/bad_apple/", "full",
             "simpleavr项目页把2010年11月标为初次撰写，以自制装置重现该网络影片的画面和声音。",
             "页面日期属于该项目写作记录，不是这一技术用法的头一例；装置方案和上下游音像许可分别看待。", ["meaning"]),
            ("early-src-badapple-teletext-2017", "https://bitshifters.github.io/posts/prods/bs-badapple.html", "full",
             "Bitshifters在项目页记录2017年发布面向BBC Micro Model B的Teletext版，介绍字符图形重现和另作的芯片音乐。",
             "这是具体机型的再实现，既不是通用设备能力证明，也不把再制音乐视为nomico原曲音轨。", ["meaning"]),
            ("early-src-badapple-alst-reissue-2026", "https://alst.net/acvs0018-lovelight-acvs/", "metadata",
             "厂牌把ACVS0018《Lovelight ACVS.》标于2026年10月4日秋季例大祭，第2轨列nomico演唱版及《东方幻想乡》原曲，第11轨列伴奏版；专辑总署名分列词、演唱和编曲。",
             "曲目和总署名对应2026年版本；不据页面日期推定2007年原盘发行、旧版各轨编曲分工或影绘投稿日期。", ["origin"]),
        )
        legacy = "early-src-badapple-history"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {legacy})
        self.assertEqual(self.refs[legacy]["claims"], ["meaning"])
        self.assertEqual(self.sources[legacy]["access_level"], "snippet")
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_historical_time_nodes_do_not_assert_a_single_first_use(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "imported"))
        self.assertEqual(origin["summary"].split("。"), [
            "上海爱丽丝幻乐团的官方原声曲目列有ZUN的游戏配乐“Bad Apple!!”",
            "Alstroemeria Records把nomico演唱的同名改编列为出自《Lovelight》，唱片目录标注原盘于2007年5月20日发行，厂牌另有2026年版",
            "DEIM 2010论文将2008年6月8日的分镜征集稿与2009年10月27日的日方影绘PV分别列出",
            "B站av706既有索引标2009年10月31日，索引所见简介引用同一日方稿号；2019年发表于B站的影绘PV十周年专栏也区分了歌曲版本、分镜稿和影绘",
            "技术演示另有2010年作者记录的自制播放装置，以及2017年Bitshifters面向BBC Micro的字符图形版本",
            "",
        ])
        self.assertEqual(self.entry["meaning"], "既可指东方Project旧作《东方幻想乡》的原曲，也常指nomico演唱的同人改编和以它配乐的黑白影绘PV。后来还有用旧电脑、字符图形或专门硬件重新呈现剪影的技术演示。")
        self.assertEqual(self.entry["notes"], "游戏原曲、唱片、分镜、影绘、转载和技术再现各有独立的作品与日期。B站索引所见简介另有追记，带日本稿号不能证明它是中国最早的上传；可复核的技术演示只对应登记的具体装置和作品。")
        self.assertEqual(self.entry["aliases"], ["Bad Apple", "黑白苹果", "烂苹果"])
        self.assertEqual(self.entry["relations"], ["early-site-treasure"])
        result = matrix()
        self.assertFalse(any("early-bad-apple" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-bad-apple")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-bad-apple", "partial", [], "unknown"))

    def test_link_only_rights_and_another_terms_shared_registry(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        old = "early-src-bili-17"
        users = {e["id"] for e in self.entries if any(r["source_id"] == old for r in e["evidence"])}
        self.assertTrue(users <= {"early-kuroko"})
        self.assertEqual(old in self.sources, bool(users))
        self.assertEqual(any(r["source_id"] == old for r in rights), bool(users))
        for sid in set(self.refs) | ({old} if users else set()):
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class CirnoClassroomEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-cirno-classroom")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_track_roles_dance_credits_and_search_listing_are_source_bounded(self):
        rows = (
            ("early-src-cirno-catalog", "https://danmaku.jp/archive/music/m017/", "metadata",
             "《東方ダンマクカグラ》官方曲目页分别列IOSYS、编曲ARM、作词夕野ヨシミ、演唱miko，以及ZUN原曲《おてんば恋娘》。",
             "这是收录游戏提供的曲目及分工信息，不是原作、MV或舞蹈的发行记录。", ["origin"]),
            ("early-src-cirno-description-2025", "https://deo-piano.com/score/page/963", "full",
             "2025年3月5日标注公开的钢琴谱商品说明，概括琪露诺在教室出算术题、解说时显出笨拙的反差。",
             "只使用文本介绍，不收录歌词、乐谱、配乐或舞蹈动作；商品公开日期属于这份谱例。", ["meaning"]),
            ("early-src-cirno-dance-archive-2008", "https://www.nicolog.jp/watch/sm5193002", "metadata",
             "ニコログ列sm5193002为2008年11月9日投稿，署恐怖。与kuu.；稿件简介存本说两人共同构思该舞的编排。",
             "日期属于舞蹈投稿；简介有后加内容，联合编舞表述不能用来确定首次编排日、所有版本归属或IOSYS原MV分工。", ["origin","meaning"]),
            ("early-src-cirno-hokudai-2014", "https://eprints.lib.hokudai.ac.jp/dspace/bitstream/2115/57352/1/Kyungjae_Jang.pdf", "full",
             "北海道大学2014年收录的張慶在博士论文印刷页码第107页讨论北海道同好在2009年1月组织的集体舞；脚注117另记现场影像于1月19日上传Niconico。",
             "论文把聚会精确日写作推定，1月19日是录像上传时间，不直接当作现场活动日、舞步创作日期或中国首传日期。", ["meaning","origin"]),
            ("early-src-cirno-bili-2015-index", "https://www.bilibili.com/video/BV1ds411U7tq/", "metadata",
             "站方公开索引为BV1ds411U7tq列2015年6月30日及题名《〖东方PV〗琪露诺的完美算数教室〖IOSYS〗》。",
             "只采公开索引所见的稿件日期和题名，不据此认定同日写入题名、核对画面或断定站内最早上传。", ["platform_usage"]),
            ("early-src-cirno-bili-essay-2024", "https://www.bilibili.com/opus/995486244312973315", "full",
             "B站专栏现正文将歌曲写作“琪露诺的完美算术教室”，把对应的翻跳称为“⑨舞”；页面标2024年11月3日编辑。",
             "这里是作者现有文字用法及后见回顾，不据此判定早期稿件首日、首次跳舞或上传频率。", ["platform_usage","meaning"]),
            ("early-src-iosys-partycastle-2009", "https://www.4gamer.net/games/097/G009768/20091127025/", "full",
             "4Gamer于2009年11月27日刊载Square Enix公告，列《琪露诺的完美算术教室》和《魔理沙偷走了重要的东西》为IOSYS提供的东方改编曲，计划在《Party Castle》活动播放。",
             "公告给出12月2日至16日的活动安排；未记录实际播放、曲目首发或普遍转载权利。", ["meaning"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {"early-src-iosys", "early-src-cirno-cover"})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_mv_date_does_not_become_the_date_of_choreography_or_bilibili(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2008-10-25", "exact", "uncertain"))
        self.assertEqual(origin["summary"], "IOSYS作品史记2008年10月25日公开MV，曲目页另列ZUN原曲及IOSYS改编的各项分工。2008年11月9日所标的Niconico舞蹈稿，保存的简介列恐怖。与kuu.共同编排。北海道大学论文记载2009年1月有北海道同好集体翻跳，并把录像上传日另记为1月19日。Square Enix的2009年活动公告将曲目列入游戏内拟用音乐。B站公开索引见2015年6月30日的“算数”题名稿件，标2024年11月3日编辑的B站专栏现正文也使用“⑨舞”。2019年IOSYS另有翻唱和混音专辑。")
        self.assertEqual(self.entry["meaning"], "IOSYS将ZUN的《おてんば恋娘》改编成的东方同人曲，用琪露诺在出题与解说算术时显出的笨拙制造角色反差；中文圈也将用这首歌翻跳的舞蹈称为“⑨舞”。")
        self.assertEqual(self.entry["notes"], "2008年10月25日仅对应官方MV公开。联合编排的署名针对登记的舞蹈版，北海道活动日与录像上传日分开。站内当前文字与旧稿件存目已可定位，B站首传时间、旧稿题名写入时刻和各地版本的编排分别待考。")
        self.assertEqual(self.entry["aliases"], ["琪露诺的完美算数教室", "⑨舞"])
        self.assertEqual(self.entry["relations"], ["early-cirno-nine"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"early-src-iosys"})
        self.assertEqual(self.refs["early-src-cirno-cover"]["claims"], ["meaning"])
        result = matrix()
        self.assertFalse(any("early-cirno-classroom" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-cirno-classroom")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-cirno-classroom", "partial", [], "exact"))

    def test_link_only_rights_and_sharing_keep_other_music_sources_intact(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        old = "early-src-cirno-song-meaning"
        self.assertNotIn(old, self.sources)
        self.assertFalse(any(r["source_id"] == old for r in rights))
        source_users = {e["id"] for e in self.entries
                        if any(r["source_id"] == "early-src-iosys" for r in e["evidence"])}
        self.assertTrue({"early-cirno-classroom", "early-marisa-stole"} <= source_users)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class FoodPrincessEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-food-princess")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_original_forum_exact_use_and_later_bilibili_variant(self):
        rows = (
            ("early-src-foodsong-forum-2012", "https://www.ourdmworld.com/forum.php?mod=viewthread&tid=7932", "full",
             "《千年食谱颂 - 洛天依》讨论串的一条回帖标2012年7月13日23时11分48秒，回帖正文使用“世界第一的吃货殿下”。",
             "这是独立论坛交流时间，不能代替B站稿件首发日期、简介版本或称呼首创时间。", ["date","meaning"]),
            ("early-src-food-princess-bili-essay-2018", "https://www.bilibili.com/opus/156243767699017847", "full",
             "B站2018年8月26日的作者专栏，在洛天依段落将“世界第一吃货殿下”列为别称。",
             "只登记作者正文使用的无“的”变体，不据该列名给官方人设或2012年B站首用定时。", ["meaning","platform_usage"]),
            ("early-src-foodsong-sina-profile-2021", "https://tech.sina.com.cn/roll/2021-08-31/doc-iktzqtyt3223826.shtml", "full",
             "新浪科技2021年8月31日刊载界面新闻报道称，H.K.君等人在2012年7月13日于B站发布《千年食谱颂》视频，粉丝将歌里的美食主题用作洛天依的吃货设定。",
             "回顾所述7月13日对应视频发布，不给出6月试听稿日期、版本标识、昵称最早写入或完整创作授权。", ["meaning"]),
        )
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_post_dates_do_not_date_shared_source_descriptions(self):
        sources = (
            ("early-src-foodsong-original", "metadata",
             ["platform_usage"], "既有索引标试听稿件于2012年6月29日投稿，所见简介载“世界第一的吃货殿下”；投稿日与简介用词的写入时刻分开。"),
            ("early-src-foodsong-pv", "metadata",
             ["platform_usage"], "既有索引为原曲加PV稿件标2012年7月13日；简介用完整称呼标注演唱，不把它当台词或上传当日的已核文案。"),
            ("early-src-luotianyi-character", "full",
             ["meaning","origin"], "2018年36氪把粉丝称呼与H.K.君制作的《千年食谱颂》联系起来；这是后来的媒体归因。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in sources} |
                         {"early-src-foodsong-forum-2012", "early-src-food-princess-bili-essay-2018",
                          "early-src-foodsong-sina-profile-2021"})
        for sid, access, claims, note in sources:
            with self.subTest(source_id=sid):
                self.assertEqual(self.sources[sid]["access_level"], access)
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        for sid in self.refs:
            matched = [r for r in rights if r["source_id"] == sid]
            self.assertEqual(len(matched), 1)
            self.assertFalse(matched[0]["relicensed_by_project"])
            self.assertFalse(matched[0]["bundled_full_work"])

    def test_2012_dated_circulation_does_not_set_a_bilibili_origin(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "《千年食谱颂》的两份B站稿件，既有索引分别标于2012年6月29日和7月13日，简介中的称呼与投稿日期分开。2012年7月13日23时11分48秒，数码宝贝世界论坛的同名歌曲讨论已有“世界第一的吃货殿下”的回帖。B站2018年专栏列出不带“的”的写法，36氪同年把粉丝称呼与H.K.君制作的同人歌曲联系起来。2021年界面新闻的回顾另说明粉丝从歌曲主题引申出吃货设定。")
        self.assertEqual(self.entry["meaning"], "洛天依同人圈用于突出她爱吃美食形象的昵称，常见全称“世界第一的吃货殿下”，也见省去“的”的写法。《千年食谱颂》是这一称呼关联的早期同人作品。")
        self.assertEqual(self.entry["notes"], "2012年为可见的称呼传播年份；论坛回帖日期与两份B站稿件的投稿日期、简介用字分别登记。旧稿文案的写入时刻、称呼最初出现的地方与日期仍待考。")
        self.assertEqual(self.entry["aliases"], ["世界第一的吃货殿下"])
        self.assertEqual(self.entry["relations"], ["early-millennium-food-song"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-foodsong-forum-2012"})
        self.assertEqual({sid for sid, ref in self.refs.items()
                          if "platform_usage" in ref["claims"] and self.sources[sid]["access_level"] == "full"},
                         {"early-src-food-princess-bili-essay-2018"})
        result = matrix()
        self.assertFalse(any("early-food-princess" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-food-princess")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-food-princess", "partial", [], "unknown"))

class GangnamEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-gangnam-style")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_six_sources_keep_release_circulation_and_bilibili_separate(self):
        rows = (
            ("early-src-gangnam-youtube", "https://blog.youtube/creator-and-artist-stories/10-years-of-youtubes-billion-views-club-psy-gangnam-style/", "full",
             "YouTube回顾PSY的《Gangnam Style》MV于2012年7月15日在该平台上线，并于同年12月21日成为该平台首部达到十亿次播放的音乐视频。",
             "上线日只对应YouTube上的原MV，十亿次是该平台的历史节点；两者都不是中文翻跳或B站首传记录。", ["origin","date"]),
            ("early-src-gangnam-cn-holiday-2012", "https://www.chinanews.com/cul/2012/10-04/4226770.shtml", "full",
             "2012年10月4日的转载报道把骑马动作与《江南Style》MV相连，并举中文改词、重剪影像和仿拍为国庆前后的传播用法。",
             "只取报道区分的改编类型，不采用各网站流量、排名或未复核的最早上传时间。", ["meaning"]),
            ("early-src-gangnam-cn-xida-2012", "https://www.chinanews.com/shipin/cnstv/2012/10-11/news105353.shtml", "full",
             "2012年10月11日刊出的中新网采访文字记载，西南大学学生将《江南Style》的舞蹈和场景改为校园版《西大Style》。",
             "10月11日是报道发布日期，正文另记记者于10月10日见到团队；不以采访时间、刊日或未复核的播放数字代替原短片上线。", ["meaning"]),
            ("early-src-kneel-hypd-2012", "https://www.cp.com.cn/Content/2013/11-10/1549175292.html", "full",
             "主办方正文记录2012年12月20日揭晓，“给跪了”入选“2012年度中国媒体十大网络用语”。 同榜还列有“江南Style”；同日的“2012年度中国媒体十大新词语”列“骑马舞”。",
             "事件日期来自正文与页面日期，不取网址目录年份。榜单反映当年传播，不代表这个词在该年首创。", ["date"]),
            ("early-src-gangnam-bili-bts-2012", "https://www.bilibili.com/video/BV1Yx411F7rX/", "metadata",
             "站方公开索引把BV1Yx411F7rX的稿件名列为《江南Style拍摄花絮(完整版)》，所示投稿日期为2012年10月31日。",
             "只采索引的标题和稿件日期；花絮的原出处、实际画面和标题最早写入时间不由索引证明。", ["platform_usage"]),
            ("early-src-gangnam-bili-skyrim-2013", "https://www.bilibili.com/video/av616818/", "metadata",
             "B站av616818稿件页标2013年6月25日，现题含“骑马舞”，现简介称自制并说明在《上古卷轴》游戏语境下拼接声轨。",
             "只登记稿件页题名、日期和作者当前简介；不是原MV、最初站内改编或旧标题写入日期。", ["platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_original_premiere_and_two_chinese_award_lists_keep_separate_roles(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "adaptation"))
        self.assertEqual(origin["summary"], "YouTube官方回顾把PSY的原MV上线记为2012年7月15日，同年12月21日另有平台播放里程碑。2012年10月中文报道记有中文改词及校园翻拍《西大Style》。B站2012年10月31日的公开索引见花絮稿件，2013年6月25日所标的《天际style》稿件现简介自述为游戏混剪。2012年12月20日，汉语盘点分别将“江南Style”列入年度十大网络用语、“骑马舞”列入年度十大新词语。")
        self.assertEqual(self.entry["meaning"], "PSY演唱的《Gangnam Style》及其MV带红的“骑马舞”。中文网络把歌名、舞步和相关模仿一起讨论，也以改词、翻拍或游戏混剪重新演绎。")
        self.assertEqual(self.entry["notes"], "2012年7月15日是原MV在YouTube上线之日。中文称呼与骑马舞的用例、年度入选和站内混剪另有各自日期。站内现行标题与页面标注的投稿时间分别采用，B站首传仍待考。")
        self.assertEqual(self.entry["aliases"], ["Gangnam Style", "骑马舞"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"early-src-gangnam-youtube", "early-src-kneel-hypd-2012"})
        self.assertEqual({sid for sid, ref in self.refs.items() if "origin" in ref["claims"]},
                         {"early-src-gangnam-youtube"})
        result = matrix()
        self.assertFalse(any("early-gangnam-style" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-gangnam-style")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-gangnam-style", "partial", ["platform_usage"], "unknown"))

    def test_primary_listing_replaces_exclusive_late_retrospective_and_keeps_link_only_scope(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertNotIn("early-src-gangnam", self.sources)
        self.assertNotIn("early-src-gangnam", {r["source_id"] for r in rights})
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class LeekspinEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-leekspin")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_each_source_has_one_precise_version_and_time_scope(self):
        rows = (
            ("early-src-leek-loituma", "https://www.loituma.fi/en/ievan-polkka-en/", "full",
             "Loituma在官网区分传统曲调、1928年发表的Eino Kettunen词、乐团1995年首张专辑收录的版本，并把Loituma Girl循环动画的传播记在2006年。",
             "1928年属于词的发表、1995年是乐团首张专辑的年份，不是录制日期；2006年是动画传开年份。乐团解释即兴无语义音节，不把全部芬兰语歌词视为无意义。", ["meaning","origin"]),
            ("early-src-leek-oto-note", "https://www.otomania.net/index.php?e=129", "full",
             "Otomania本人页面标2007年9月3日，写明用VOCALOID2做《Ievan Polkka》；现页的追记另提たまご协作并链接Niconico完成版。",
             "页面标日属于作者记事；未标时间的追记不能证成完成版在同日上线。", ["origin"]),
            ("early-src-leek-oto-account", "https://www.otomania.net/index.php?e=130", "full",
             "Otomania于2007年9月5日记述自己制作歌声与动画、たまご绘制角色，以及先发布试作再上传完成版的过程。",
             "这是参与者记录的分工；试作、完成版和更早的甩葱动画不能合称同一原作，也不据参与记录推断转载授权。", ["origin"]),
            ("early-src-leek-jstage-2008", "https://www.jstage.jst.go.jp/article/jasmin/2008s/0/2008s_0_82/_pdf", "full",
             "梅本克在经营信息学会2008年春季研究发表会论文中列出Niconico稿件sm982882题名与2007年9月4日投稿日。",
             "时点针对该具体Niconico稿件，不是作者预告、芬兰民歌的年代或B站首发。", ["origin"]),
            ("early-src-leek", "https://games.sina.com.cn/x/n/2011-05-26/1048500931.shtml", "full",
             "新浪游戏2011年5月26日的报道说明中文“甩葱歌”对应《Ievan Polkka》，并把Loituma Girl及Otomania的初音未来版分为不同传播环节。",
             "此处采用当时的中文叫法和版本区分；文章对早期作词年代、源动画戏中歌声和音节的概括不用来核定原貌。", ["meaning"]),
            ("early-src-leek-bili-2014", "https://www.bilibili.com/video/BV15s411Z7a8/", "metadata",
             "B站公开索引显示BV15s411Z7a8标为2014年2月8日投稿，索引题名含“甩葱歌”。",
             "只采题名和稿件日期，题名中关于动画史的用语不是独立事实；不凭索引核定实际配乐、画面或首传。", ["platform_usage"]),
            ("early-src-leek-bili-essay-2022", "https://www.bilibili.com/opus/704582534564937812", "full",
             "B站专栏现正文把初音未来演唱版《Ievan Polkka》写作“甩葱歌”，并在游戏教程曲语境中使用；页上标2022年9月11日。",
             "当前专栏用例并不补足早期B站搬运史，文章的游戏记述不替代逐作发行与曲目档案。", ["meaning","platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_exact_known_times_do_not_collapse_into_one_creation_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "Loituma官网区分传统曲调、1928年发表的词和乐团1995年首张专辑收录的版本，并记Loituma Girl在2006年传开。Otomania在2007年9月3日标记的作者笔记写到初音版；其9月5日笔记记录了与たまご的协作和试作、完成版的先后。2008年论文所记完成稿sm982882标2007年9月4日投稿。2011年新浪游戏已用“甩葱歌”作中文称呼；B站2014年稿件索引与页面标2022年9月11日的专栏现文也见该词。")
        self.assertEqual(self.entry["meaning"], "芬兰歌曲《Ievan Polkka》与甩葱循环动画结合后在中文网络流行的名字，也可专指Otomania用初音未来合成演唱的版本。Loituma即兴演唱的无语义音节不同于歌曲的芬兰语歌词。")
        self.assertEqual(self.entry["notes"], "乐团专辑版本、Loituma Girl循环、初音试作及完成版、中文名称各有独立证据。早期循环动画的首传与B站最早投稿仍待考，不能从乐团回顾、旧索引标题或中文用语推定。")
        self.assertEqual(self.entry["aliases"], ["Ievan Polkka", "Leekspin"])
        self.assertFalse(any("date" in r["claims"] for r in self.refs.values()))
        result = matrix()
        self.assertFalse(any("early-leekspin" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-leekspin")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-leekspin", "partial", [], "unknown"))

    def test_text_only_evidence_keeps_media_out_of_the_corpus(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertEqual({sid for sid, ref in self.refs.items()
                          if "platform_usage" in ref["claims"] and self.sources[sid]["access_level"] == "full"},
                         {"early-src-leek-bili-essay-2022"})
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class MarisaStoleEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-marisa-stole")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_credits_title_template_and_early_bilibili_metadata_are_bounded(self):
        rows = (
            ("early-src-marisa-label-reissue", "https://booth.pm/zh-cn/items/8331726", "metadata",
             "IOSYS《東方乙女囃子》新装版第2轨列原曲《人形裁判 ～ 人の形弄びし少女》、ARM编曲及藤咲かりん演唱；专辑总说明另为全部所列原曲署名ZUN。",
             "使用再版曲目及署名，不以商品页或再版日期推断2006年原盘、MV或伴随舞蹈的发行。", ["origin"]),
            ("early-src-marisa-album-catalog", "https://gensokyoradio.net/music/album/10619/", "metadata",
             "Gensokyo Radio的《東方乙女囃子》目录标2006年8月13日、Comic Market 70，并将《魔理沙は大変なものを盗んでいきました》列为第2轨。",
             "这是唱片目录所标发行，不是官方MV公开日期、Niconico发稿日期或早期中文译名的时间。", ["origin"]),
            ("early-src-marisa-ascii-kagi-2008", "https://ascii.jp/elem/000/000/096/96036/", "full",
             "ASCII.jp标2008年1月7日更新的采访，将受访者カギ列为该宣传Flash的制作者，并讨论IOSYS的Flash在Niconico上的MAD使用。",
             "这是页面更新标记，不是采访发生日或原片首发日；作者谈及传播的态度不等于向所有人授权。", ["origin","meaning"]),
            ("early-src-marisa-nicoten", "https://w.atwiki.jp/nicoten/pages/155.html", "full",
             "旧社区辞典现文区分IOSYS歌曲与宣传Flash，并把相同形式的MAD归称“盗んでいきましたシリーズ”，列有Niconico稿号sm511。",
             "只取分类写法与所列稿号，不据词典认定标签首次使用、原稿精确投稿日、删除原因或全部仿作权利。", ["meaning","origin"]),
            ("early-src-marisa-bili-metro-2015", "https://www.bilibili.com/video/BV1Cs411S7hd/", "metadata",
             "B站公开索引为BV1Cs411S7hd列2015年3月14日，题名将主语换成“魔都地铁”，并以“音MAD”标示。",
             "只采现存索引题名与稿件日期；不认定同日写入题名、实际采样音轨或B站首次使用。", ["platform_usage"]),
            ("early-src-marisa-bili-essay-2026", "https://www.bilibili.com/opus/1247499957231943702", "full",
             "页面标2026年9月13日的B站专栏，现正文以“魔理沙偷走了重要的东西”指IOSYS版本，并举2024年麦当劳日文改编为后续例子。",
             "仅记作者直接使用的中文作品名与改编语境；不以本文确认合作审批、下架原因、首发日期或普遍授权。", ["meaning","platform_usage"]),
            ("early-src-iosys-partycastle-2009", "https://www.4gamer.net/games/097/G009768/20091127025/", "full",
             "4Gamer于2009年11月27日刊载Square Enix公告，列《琪露诺的完美算术教室》和《魔理沙偷走了重要的东西》为IOSYS提供的东方改编曲，计划在《Party Castle》活动播放。",
             "公告给出12月2日至16日的活动安排；未记录实际播放、曲目首发或普遍转载权利。", ["meaning"]),
        )
        legacy = {"early-src-iosys", "early-src-marisa-remix"}
        self.assertEqual(set(self.refs), {r[0] for r in rows} | legacy)
        self.assertEqual(self.refs["early-src-marisa-remix"]["claims"], ["platform_usage"])
        self.assertEqual(self.sources["early-src-marisa-remix"]["access_level"], "metadata")
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_album_release_mv_original_and_later_bilibili_works_keep_their_own_dates(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2006-11-01", "exact", "adaptation"))
        self.assertEqual(origin["summary"], "唱片目录把收录这首改编的《東方乙女囃子》标于2006年8月13日；IOSYS官方作品史另记同年11月1日公开MV。ASCII.jp于2008年标注更新的采访称カギ参与制作宣传Flash，并讨论其在Niconico上的MAD改编；旧社区辞典称相关作品为“盗んでいきましたシリーズ”。Square Enix的2009年游戏活动公告将本曲列入播放计划。B站公开索引有标于2015年3月14日的地铁音MAD仿题，2020年手书的现题另换角色、简介注明IOSYS原作，2026年B站文章正文仍使用完整中文名。")
        self.assertEqual(self.entry["meaning"], "IOSYS以ZUN曲目为基础制作的东方同人曲及宣传Flash，也指模仿它的音乐、手书和MAD。换掉题名中的“魔理沙”仍保留“偷走了重要的东西”时，可以用作致敬标题。")
        self.assertEqual(self.entry["notes"], "2006年11月1日是官方MV的公开日；唱片发行、日方稿号、站内衍生稿件及其现行题名分别登记。2015年可定位的中文仿题不等于B站首传、原片搬运或原作者授权。")
        self.assertEqual(self.entry["aliases"], ["魔理沙は大変なものを盗んでいきました", "魔理莎偷走了重要的东西"])
        self.assertEqual(self.entry["relations"], ["early-cirno-classroom", "early-otomad"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"early-src-iosys"})
        result = matrix()
        self.assertFalse(any("early-marisa-stole" in c["date_supported_entry_ids"] for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-marisa-stole")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-marisa-stole", "partial", [], "exact"))

    def test_replaced_exclusive_snippet_and_shared_iosys_rights(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        old = "early-src-marisa-song"
        self.assertNotIn(old, self.sources)
        self.assertFalse(any(r["source_id"] == old for r in rights))
        source_users = {e["id"] for e in self.entries
                        if any(r["source_id"] == "early-src-iosys" for r in e["evidence"])}
        self.assertTrue({"early-cirno-classroom", "early-marisa-stole"} <= source_users)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class MillenniumFoodSongEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-millennium-food-song")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_song_versions_and_credits_match_independent_source_layers(self):
        rows = (
            ("early-src-foodsong-forum-versions-2012", "https://www.dmdjz.com/post/114747", "full",
             "标2012年7月17日15时53分的论坛报道分别列“试听版”和“完整版”，说完整版PV已公开，并把词曲、编曲和调教列给H.K.君。",
             "日期属于论坛报道，不能认作两个版本的上架日；只采该帖的版本区分与署名文字，不收录歌词或媒体。", ["origin","meaning"]),
            ("early-src-foodsong-newsweekly", "https://www.jiemian.com/article/620086.html", "full",
             "界面新闻2016年4月22日刊载中国新闻周刊报道，称《千年食谱颂》曾作洛天依的官方试听曲，并引述词曲作者H.K.君说明创作出发点。",
             "保留对试听用途和创作的归属，不用后来的报道日期替换原稿日期，不把官方采用视为作品全体权利已开放。", ["meaning","origin"]),
            ("early-src-foodsong-stage-2019", "https://ycpai.ycwb.com/ycppad/content/2019-05/19/content_405134.html", "full",
             "羊城派2019年5月19日刊发的现场报道把《千年食谱颂》列入5月18日荔枝声音节的全息演出曲目。",
             "5月18日是所报演出日期，5月19日是发稿日期；演出不等于2012年曲目首发、PV版本或授权声明。", ["meaning"]),
            ("early-src-foodsong-bili-retro-2020", "https://www.bilibili.com/opus/387664005841219259", "full",
             "B站专栏页面标2020年5月10日，其作者正文用“千年食谱颂”作条目标题，并把2012年7月13日的记录和《原曲+PV》卡片联系。",
             "仅采用站内作者现有文字与明确所指的稿件；不据排行榜复原历史观看数据或把其记载当原投稿当日文案。", ["platform_usage"]),
            ("early-src-foodsong-sina-profile-2021", "https://tech.sina.com.cn/roll/2021-08-31/doc-iktzqtyt3223826.shtml", "full",
             "新浪科技2021年8月31日刊载界面新闻报道称，H.K.君等人在2012年7月13日于B站发布《千年食谱颂》视频，粉丝将歌里的美食主题用作洛天依的吃货设定。",
             "回顾所述7月13日对应视频发布，不给出6月试听稿日期、版本标识、昵称最早写入或完整创作授权。", ["meaning"]),
        )
        existing = (
            ("early-src-foodsong-original", "metadata",
             ["origin","date","platform_usage"], "既有索引标BV1Lx411F7cQ于2012年6月29日投稿，试听用途由同期版本报道及后来的新闻周刊报道佐证；日期只对应这份稿件。"),
            ("early-src-foodsong-pv", "metadata",
             ["origin","platform_usage"], "BV1Jx411F7tf索引标2012年7月13日，题名为原曲加PV，简介把词曲和视频企划分别列给H.K.君与平安夜的噩梦；该日期不替代试听稿件日期。"),
            ("early-src-luotianyi-character", "full",
             ["meaning","origin"], "36氪将H.K.君的歌曲和粉丝称呼关联起来；角色称呼不是作品标题，报道也没有原帖日期。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows + existing})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)
        for sid, access, claims, note in existing:
            with self.subTest(source_id=sid):
                self.assertEqual(self.sources[sid]["access_level"], access)
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_demo_metadata_does_not_admit_unsupported_full_origin_time(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "哔哩哔哩既有索引标2012年6月29日、7月13日分别投稿，后者题名注明原曲加PV。同期7月17日动漫大家族的报道分列试听版和完整版，并列H.K.君的创作分工；PV索引另署视频企划平安夜的噩梦。2016年中国新闻周刊的报道引述词曲作者，并记载该曲曾作官方试听曲，36氪后来将歌曲和粉丝称呼联系起来。羊城派的2019年报道另记舞台演出，B站标2020年的专栏现正文直接列出歌名和PV关联，2021年界面新闻的回顾另记7月13日视频与粉丝设定。")
        self.assertEqual(self.entry["meaning"], "H.K.君为洛天依创作的美食主题歌曲及相关PV，也曾用作洛天依的试听曲。它与“吃货殿下”昵称关系密切，但作品题名和角色称呼各指不同对象。")
        self.assertEqual(self.entry["notes"], "2012年6月29日仅作所登记的试听稿件日期；7月13日是另一份原曲加PV稿件，7月17日是区分二者的同期报道。可核节点不能确定歌曲第一次公开、原稿完整内容、旧说明的写入时间或全部创作授权。")
        self.assertEqual(self.refs["early-src-foodsong-newsweekly"]["note"], "报道引述词曲作者，另记该曲曾作官方试听曲。")
        self.assertEqual(self.entry["aliases"], ["千年食譜頌"])
        self.assertEqual(self.entry["relations"], ["early-food-princess"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]},
                         {"early-src-foodsong-original"})
        result = matrix()
        self.assertFalse(any("early-millennium-food-song" in c["date_supported_entry_ids"]
                             for c in result["cells"]))
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-millennium-food-song")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-millennium-food-song", "partial", [], "unknown"))

    def test_shared_sources_stay_link_only_and_do_not_become_platform_body(self):
        rights = json.loads((ROOT/"references"/"rights.json").read_text(encoding="utf-8"))["sources"]
        self.assertEqual({sid for sid, ref in self.refs.items()
                          if "platform_usage" in ref["claims"] and self.sources[sid]["access_level"] == "full"},
                         {"early-src-foodsong-bili-retro-2020"})
        for sid in self.refs:
            with self.subTest(source_id=sid):
                matches = [r for r in rights if r["source_id"] == sid]
                self.assertEqual(len(matches), 1)
                self.assertFalse(matches[0]["relicensed_by_project"])
                self.assertFalse(matches[0]["bundled_full_work"])

class OrdinaryDiscoEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-ordinary-disco")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_sources_separate_original_date_credit_and_reinterpretations(self):
        rows = (
            ("early-src-disco-tsinghua", "https://qxcm.tsjc.tsinghua.edu.cn/pc/folder120/folder128/2018-12-08/1055.html", "full",
             "清新时报2018年12月8日署名报道将原曲在B站出现记为2015年3月21日，区分洛天依和言和两套合成声库，并描述作品反复使用“普通”一词。",
             "是对歌曲及其传播的文字回顾；不以报道验证逐句歌词、播放总量或跨平台最早记录。", ["meaning","origin","date"]),
            ("early-src-disco-sanwu-apple", "https://music.apple.com/us/album/%E6%99%AE%E9%80%9Adisco-single/1762798507", "metadata",
             "Apple Music现行唱片条目把同名人声单曲列在三无Marblue名下，页面标2015年3月21日。",
             "只记该目录现行署名和标示日期；不推断上架时间、首录、原音轨或先于其他版本。", ["meaning"]),
            ("early-src-disco-huatong-2015", "https://ent.sina.com.cn/y/yneidi/2015-08-12/doc-ifxftvni8970842.shtml", "full",
             "2015年8月12日新浪报道说近日发行花僮演唱的重新编曲版本，同时明确原作词曲由ilem负责。",
             "8月12日是报道所标日期，不是该版精确发行日；报道不判定哪位歌手最早翻唱。", ["meaning"]),
            ("early-src-disco-new-year", "https://ent.sina.com.cn/music/zy/2016-01-01/doc-ifxneept3487597.shtml", "full",
             "2016年1月1日刊出的现场报道记载，李宇春在12月31日湖南卫视跨年演唱会上演出改编版《普通Disco》。",
             "报道刊日与2015年12月31日的演出日不同；节目改编不等于真人首唱或原曲的再发行。", ["meaning"]),
            ("early-src-disco-ciwei", "https://www.jiemian.com/article/3013111.html", "full",
             "刺猬公社采访中，ilem回忆灵感来自机械课把普通螺钉郑重介绍的反差；文中另称张亚东制作李宇春跨年所唱的改编版本。",
             "灵感是受访者回忆，不是创作时刻；节目名称中的2016年不替代现场报道的实际演出日。", ["meaning","origin"]),
            ("early-src-disco-bili-interview", "https://www.bilibili.com/opus/411726740503166524", "full",
             "B站所刊情报姬访谈页面标2020年7月14日，正文将《普通DISCO》列为ilem于2015年创作的作品，并记录他回顾该曲带来的机会。",
             "该站是访谈刊载处，稿首自报公众号首发；不以这篇访谈证明原曲精确发稿、歌词文本或关于《达拉崩吧》的创作答语同样适用于此曲。", ["meaning","origin","platform_usage"]),
        )
        original = "early-src-disco-bili"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {original})
        self.assertEqual((self.sources[original]["access_level"], self.refs[original]["claims"]),
                         ("metadata", ["origin", "date", "platform_usage"]))
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_prose_and_matrix_use_only_original_submission_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2015-03-21", "exact", "uncertain"))
        self.assertEqual(origin["summary"], "ilem的B站原投稿标2015-03-21，清新时报的回顾独立记同日及两套合成声库。刺猬公社采访中，ilem把灵感归于机械课郑重介绍普通螺钉的反差；情报姬在B站刊载的访谈另记2015年的创作关系。Apple Music现行目录署名三无Marblue；新浪当年8月报道花僮重新编曲后的演唱，并于次年1月1日报道李宇春在2015年12月31日湖南卫视跨年演出改编版。")
        self.assertEqual(self.entry["meaning"], "ilem作词作曲、使用洛天依和言和两套声库合成歌声的中文DISCO歌曲。歌里反复出现“普通”，作品名也用来指花僮、三无Marblue、李宇春等人声版本，具体版本随署名和演出语境区分。")
        self.assertEqual(self.entry["notes"], "2015-03-21指B站原投稿日期；Apple Music人声单曲的标示日期、花僮版报道日及李宇春跨年演出日各属不同版本或载体。两套声库与人声版本分列，保存来源所见文字和目录信息。")
        self.assertEqual(self.entry["aliases"], ["普通的DISCO"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]},
                         {"early-src-disco-bili", "early-src-disco-tsinghua"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-ordinary-disco")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-ordinary-disco", "partial", [], "exact"))
        self.assertTrue(any("early-ordinary-disco" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_single_interview_and_rights_for_each_referenced_source(self):
        rights_path = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(rights_path.read_text(encoding="utf-8"))["sources"]}
        old = "early-src-disco-interview"
        self.assertNotIn(old, self.sources)
        self.assertNotIn(old, rights)
        self.assertFalse(any(old == r["source_id"] for e in self.entries for r in e["evidence"]))
        self.assertEqual(self.sources["early-src-disco-bili-interview"]["source_type"], "primary")
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class PlatinumDiscoEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "early-platinum-disco")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_credits_dance_and_outside_remix_claims_are_independently_scoped(self):
        rows = (
            ("early-src-platinum-monaca", "https://monaca.jp/wiki/%E7%99%BD%E9%87%91%E3%83%87%E3%82%A3%E3%82%B9%E3%82%B3", "full",
             "音乐制作方MONACA的作品页列meg rock作词、神前暁作曲与编曲，演唱标阿良々木月火（井口裕香）。",
             "用于作品职务署名和片头曲对应；不从此页推定电视首播时刻、宅舞作者或许可范围。", ["meaning","origin"]),
            ("early-src-platinum-nico-2012", "https://www.nicozon.net/watch/sm17135289", "metadata",
             "存档给sm17135289标2012年3月3日，现简介将《白金ディスコ》与吉幾三《俺ら東京さ行ぐだ》并列说明混合改编。",
             "取站外标题、投稿字段及现简介；简介含后续更新，不据此核原音、编辑时间、最早改编或B站记录。", ["meaning"]),
            ("early-src-platinum-dance-original", "https://www.bilibili.com/video/av227625/", "metadata",
             "B站av227625稿件页显示2012年3月9日；作者现简介称部分动作是原创，现题名把作品称为自己的第七作。",
             "节目曲与用户编舞分别署名；不把现题名或自述的写入时刻等同投稿日，也不据此确定整套编舞首创、站内首传或动作细节。", ["meaning","platform_usage"]),
            ("early-src-platinum-thepaper-dance", "https://www.thepaper.cn/newsDetail_forward_23100398", "full",
             "2023年5月17日的澎湃新闻评论将《白金迪斯科》和《恋爱循环》并列讨论，写两首热门曲子对大众宅舞印象的影响。",
             "这是记者回顾和评论，不证明某一版的编舞来源、当时用户覆盖人数或明确放大路径。", ["meaning"]),
            ("early-src-platinum-bili-dance-text", "https://www.bilibili.com/opus/1139173726657445888", "full",
             "B站页面标2025年11月25日，专栏现标题及舞蹈BGM标目并列“白金ディスコ”“白金Disco”“白金迪斯科”，并明确指《伪物语》片头。",
             "取作者的舞蹈配乐标目及作品对应；不引歌词、不采用时间轴或附件，也不以此追溯2012年用语写入日。", ["meaning","platform_usage"]),
        )
        shared = "early-src-love-dance"
        official, disc = "early-src-platinum-official", "early-src-platinum-disc"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {official, disc, shared})
        self.assertEqual((self.sources[official]["title"], self.sources[official]["supports"]),
                         ("阿良々木月火(CV:井口裕香）が歌う「白金ディスコ」着うた（R）配信！", "Aniplex在2012年3月2日说明《白金ディスコ》是つきひフェニックス篇片头曲，由阿良々木月火（井口裕香）演唱，3月3日开始铃声配信。"))
        self.assertEqual((self.sources[disc]["title"], self.sources[disc]["supports"], self.sources[disc]["limitations"]),
                         ("偽物語 第四巻 / つきひフェニックス（上）", "Aniplex商品页列2012年7月25日发行第四卷《つきひフェニックス（上）》，限量版所附特典CD收录篇章主题歌《白金ディスコ》。", "第四卷特典是不同于3月铃声的发行节点，不当作歌曲唯一首次公开或电视首播。"))
        self.assertEqual(self.refs[official]["claims"], ["meaning", "origin", "date"])
        self.assertEqual(self.refs[disc]["claims"], ["origin", "date"])
        self.assertEqual((self.sources[shared]["access_level"], self.refs[shared]["claims"], self.refs[shared]["note"]),
                         ("metadata", ["platform_usage"], "2012年4月13日的后续《恋爱循环》稿件现简介把av227625标为前作“白金迪斯科”。"))
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_separate_2012_nodes_and_platform_adaptation(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "adaptation"))
        self.assertEqual(origin["summary"], "Aniplex在2012年3月2日公布篇章片头曲及3月3日铃声配信；7月25日收录本曲的是《伪物语》第四卷上篇限量版的特典CD。MONACA另列原曲词、曲与演唱署名。同年3月3日已有日本站外混音稿件存档；咬人猫的B站宅舞av227625稿件页标2012年3月9日，现简介只自述部分动作原创，4月13日的后续稿件现简介又以“白金迪斯科”指回该前作。澎湃新闻评论讨论这首歌的宅舞印象，B站2025年配乐专栏现文并列三种题名。")
        self.assertEqual(self.entry["meaning"], "《伪物语》つきひフェニックス篇的片头曲，由角色阿良良木月火（声优井口裕香）演唱，meg rock作词，神前暁作曲、编曲。中文语境中的“白金迪斯科”也可指使用这首歌的宅舞或混音改编。")
        self.assertEqual(self.entry["notes"], "2012年对应动画片头曲和早期改编的不同记录。3月3日的铃声配信、3月9日的宅舞投稿及7月25日第四卷特典各有自己的载体；宅舞稿件的现题名、自述及后作链接不等于原始编辑时间或整套编舞首创。")
        self.assertEqual(self.entry["aliases"], ["白金ディスコ", "白金Disco"])
        self.assertEqual(self.entry["relations"], ["early-ordinary-disco"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == "early-platinum-disco")
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("early-platinum-disco", "partial", [], "unknown"))
        self.assertFalse(any("early-platinum-disco" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_exclusive_redundant_metadata_retires_without_changing_shared_registration(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        self.assertNotIn("early-src-platinum", self.sources)
        self.assertNotIn("early-src-platinum", rights)
        shared = "early-src-love-dance"
        consumers = {e["id"] for e in self.entries if any(ref["source_id"] == shared for ref in e["evidence"])}
        self.assertTrue({"early-love-circulation", self.entry["id"]} <= consumers)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class DihuaEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-dihua")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_literal_variants_and_actual_bilibili_text_are_distinct(self):
        rows = (
            ("mid-src-dihua-overlord-characters", "https://overlord-anime.com/_season2/character/",
             "动画官网角色介绍列安兹为公会领袖，并称迪米乌哥斯是纳萨力克第七层的守护者，对莫莫伽忠诚。",
             "角色身份与从属关系用来定位背景；人物介绍不定位误读桥段的集数或台词，也不记载中文称呼的形成。", ["origin"]),
            ("mid-src-dihua-jjwxc", "https://wap.jjwxc.net/book2/4704489",
             "晋江小说《妖妃死于一百天后》现简介以“全员迪化”说明作品叙事，并把“迪化”释为角色对他人行为脑补、自我说服。",
             "只采原站作品简介中的用词与解释，不用小说开载、更新或章节日期替代简介写入时刻。", ["meaning"]),
            ("mid-src-dihua-thepaper", "https://www.thepaper.cn/newsDetail_forward_10706365",
             "2021年1月9日澎湃刊发的2020年网文书单，以“全员迪化”描述《我真不是邪神走狗》，并将“迪化流”解释为借人物脑补制造叙事反差的写法。",
             "2020是所回顾年度，2021年1月9日是本文标示日期；书单对流派热度的判断不等于首创或首传证据。", ["meaning"]),
            ("mid-src-dihua-chinawriter", "https://www.chinawriter.com.cn/n1/2021/0412/c404027-32075717.html",
             "中国作家网2021年4月12日刊载报道，以起点读书2020年度TOP热词为例，列有“思想迪化”。",
             "只支持该平台榜单所列相关词形与流行语境，不将“思想迪化”当作完整“全员迪化”同一次入榜，也不推定首用。", ["date"]),
            ("mid-src-dihua-bili-pku-literature", "https://www.bilibili.com/opus/694993620519878674",
             "北大网络文学论坛在B站的页面标2022年8月16日，谭天在正文用“迪化”解释《亏成首富从游戏开始》中员工把主角的亏钱决定理解成商业远见。",
             "这是站内署名文章的简称用例，并非原作连载时即使用该简称、视频弹幕记录或流行度统计。", ["meaning", "platform_usage"]),
        )
        shared = "mid-src-layer-cow"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {shared})
        self.assertEqual((self.sources[shared]["access_level"], self.refs[shared]["claims"], self.refs[shared]["note"]),
                         ("full", ["meaning", "origin", "date"], "奶牛关页面标发布于2020年5月6日；题名编号是20200502。正文直接写“全员迪化”，把命名解释为《OVERLORD》中迪米乌哥斯对安兹的脑补；有关B站弹幕是作者描述，不是弹幕原条。"))
        for sid, url, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_commentary_date_does_not_become_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "奶牛关标2020年5月6日的文章使用“全员迪化”，将名称与《OVERLORD》中迪米乌哥斯对安兹言行的过度解读相联系。动画官网的人物介绍交代两人的身份与从属关系。澎湃2021年刊出的2020年网文书单把该词用于小说并解释“迪化流”；中国作家网报道的起点2020年度热词列的是“思想迪化”。晋江的作品简介现文使用完整词形。B站页面标2022年8月16日的北大网络文学论坛文章则用简称“迪化”分析一部网文的反转。")
        self.assertEqual(self.entry["meaning"], "把别人无意或普通的举动脑补成高明布局。“全员迪化”强调多个人都这样过度解读；网文评论也借“迪化流”指用这种误读推动反转的写法。")
        self.assertEqual(self.entry["notes"], "2020年5月6日是奶牛关所标文章发布时间，题名中的20200502是题名编号。《OVERLORD》关联来自评论者对情节的解释；动画官网只提供角色背景。奶牛关转述早期B站弹幕；现有直接的站内文字用例为后续专栏中的简称。")
        self.assertEqual(self.entry["aliases"], ["迪化", "迪化严重"])
        self.assertEqual(self.entry["relations"], ["mid-layer-cake"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"mid-src-dihua-chinawriter", "mid-src-layer-cow"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-dihua", "partial", [], "unknown"))
        self.assertFalse(any("mid-dihua" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_shared_article_registration_and_rights_remain_usable_by_other_term(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        shared = "mid-src-layer-cow"
        consumers = {e["id"] for e in self.entries if any(ref["source_id"] == shared for ref in e["evidence"])}
        self.assertTrue({"mid-layer-cake", self.entry["id"]} <= consumers)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class DontStopEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-dont-stop")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_episode_awards_translation_and_platform_reuse_have_different_claims(self):
        rows = (
            ("mid-src-dont-stop-official-ep48", "https://www.g-tekketsu.com/2nd/story/48.php", "full",
             "动画官网《约束》条目列为全剧第48话，标2017年3月19日播出。",
             "此页给出集数、标题和播出日，不是逐字台本、中文翻译版本或任何平台发稿日期。", ["origin", "date"]),
            ("mid-src-dont-stop-mbs", "https://www.mbs.jp/g-tekketsu/sp/select/list2/13307.shtml", "full",
             "日本播出方MBS的名场面回顾在“背中”和“鉄華団団長”条目描述奥尔加继续前行。",
             "此为播出方的剧情概述，不是逐字台本，也不定位中文译句或站内用字。", ["origin"]),
            ("mid-src-dont-stop-getnews-2017", "https://getnews.jp/archives/1985197", "full",
             "主办方2017年12月1日公布自家动画流行语大赏，以日文短句“止まるんじゃねぇぞ…”列铜奖，正文归为奥尔加的台词。",
             "此为ガジェット通信的2017一般投票，不是ニコニコ×pixiv的2018榜或词形首次使用。", ["meaning"]),
            ("mid-src-dont-stop-gcores-2018", "https://www.gcores.com/articles/98241", "full",
             "机核2018年5月8日的中文署名评论列“不要停下来啊”与日语短句对应，归于奥尔加临终，并讨论观众据场景作二创。",
             "用同期评论中的译法与所述改编，不采用其个人评价、投票因果、初次传播结论或伤情细节。", ["meaning", "origin"]),
            ("mid-src-dont-stop-bili-slime", "https://www.bilibili.com/video/BV1bW41117qL/", "metadata",
             "哔哩哔哩索引列BV1bW41117qL题为《停不下来的奥尔加·史莱姆团长》，稿件日期2018年10月10日。",
             "索引支持稿件题名、日期和角色移用线索，不据此核视频剧情、题名初次写入、站内首传或当年弹幕数。", ["platform_usage"]),
            ("mid-src-dont-stop-bili-parody", "https://www.bilibili.com/opus/373631810810589177", "full",
             "B站页面标2020年4月2日，作者在奥尔加的拟制游戏技能说明中写“不要停下来啊”，把台词移用到虚构角色设定。",
             "站内作者现正文是戏仿用例，不是游戏生产或官方删减资料，不证明首个中文二创。", ["meaning", "platform_usage"]),
            ("mid-src-dont-stop-uru-press", "https://prtimes.jp/main/html/rd/p/000000550.000013546.html", "full",
             "Sony Music Labels在2017年1月15日的公告注明，Uru《フリージア》作为动画新片尾曲当日开始播出，并预告2月15日发行歌曲单曲。",
             "歌名、片尾采用与单曲发行是分开的事实；不据此校对第48话混音、复制歌词或把其当作台词的等义词。", ["meaning"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_useful_original_airing_and_exact_alias_do_not_backdate_chinese_reuse(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2017-03-19", "exact", "adaptation"))
        self.assertEqual(origin["summary"], "动画官网将全剧第48话《约束》的播出日列为2017年3月19日；MBS的名场面回顾描述奥尔加继续向前的场景。2017年12月，ガジェット通信在自办大赏中把奥尔加的日文短句列为铜奖。2018年5月机核署名评论并列了中日短句；B站有2018年10月稿件的仿题索引，页面标2020年4月的一篇站内文章把完整中文短句写进虚构游戏的角色技能。")
        self.assertEqual(self.entry["meaning"], "《机动战士高达 铁血的奥尔芬斯》中奥尔加临终话语的中文流传说法，对应日语“止まるんじゃねぇぞ”。二创可把他持续前行的反差挪到其他作品、游戏或配音中。")
        self.assertEqual(self.entry["notes"], "2017年3月19日是原动画第48话的播出日；场景、日语短句的媒体归属和中文用例分别有来源。中文译句首见及站内首次使用未定位。与场景相联的“希望之花”是音乐联想，官方音乐资料登记片尾曲为Uru《フリージア》，不列作台词别名。")
        self.assertEqual(self.entry["aliases"], ["止まるんじゃねぇぞ"])
        self.assertEqual(self.entry["tags"], ["团长你在干什么啊"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"mid-src-dont-stop-official-ep48"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-dont-stop", "partial", [], "exact"))
        self.assertTrue(any("mid-dont-stop" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_retired_snippet_and_new_provenance_have_consistent_rights(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        self.assertNotIn("mid-src-olgab", self.sources)
        self.assertNotIn("mid-src-olgab", rights)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class FacePositionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-face-position")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_historical_definition_rank_and_platform_text_have_distinct_scope(self):
        rows = (
            ("mid-src-face-position-17173-2015", "https://news.17173.com/content/05062015/161003355.shtml", "full",
             "17173标2015年5月6日的游戏文章已把“颜表立”解释为用弹幕颜色表达支持，举拳皇直播中海蓝色弹幕与莉安娜的对应为例。",
             "日期属于文章，举例不是单条弹幕原件；不把游戏活动、角色或文章当作该词命名来源。", ["meaning"]),
            ("mid-src-face-position-rwby-2015", "https://yunlu18.net/?p=3416", "full",
             "2015年11月15日首映观后文现正文把B站“颜表立”使用与《RWBY》播映相联系。",
             "只采作者同期观察；首映、原作播出与撰文日期各属不同事件，文章不定位首条弹幕或首创者。", ["meaning"]),
            ("mid-src-face-position-bili-rwby-meta", "https://www.bilibili.com/video/av2734906/", "metadata",
             "B站av2734906稿件页显示2015年8月14日，现行《RWBY》日配预告页面有“颜表立”标签。",
             "只读页面元数据；标签不是弹幕，也不随稿件日期自动获得2015年写入时间。", ["platform_usage"]),
            ("mid-src-face-position-bili-re-2020", "https://www.bilibili.com/opus/417006419244027287", "full",
             "B站页面标2020年7月28日，作者在《Re:从零开始的异世界生活》人物讨论中以“颜表立”称观众对雷姆的支持。",
             "只记录专栏现正文的直接词例及作者对弹幕的叙述，不据此定位弹幕、发送日期或统计人数。", ["meaning", "platform_usage"]),
        )
        self.assertEqual(self.refs["mid-src-face-position-17173-2015"]["note"],
                         "17173标2015年5月6日的文章已写下完整词形，语境包括拳皇直播；文章日期不代表创词时间。")
        annual, ifanr = "mid-src-annual18", "mid-src-2018-danmu-ifanr"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {annual, ifanr, "early-src-high-energy-annual18-rank"})
        self.assertEqual((self.refs[annual]["claims"], self.refs[annual]["note"]),
                         (["date"], "IT之家同日报道列“颜表立”，支持入榜日期；共享报道的“真实”数据不移植给本词。"))
        self.assertEqual((self.refs[ifanr]["claims"], self.refs[ifanr]["note"]),
                         (["meaning"], "爱范儿以动画角色的发色、服饰和弹幕应援解释词义；文中的《RWBY》起源说不是可定位原件。"))
        sina = self.sources["early-src-high-energy-annual18-rank"]
        self.assertEqual((sina["url"], sina["access_level"]),
                         ("https://tech.sina.com.cn/i/2018-12-27/doc-ihqhqcis0756592.shtml", "full"))
        self.assertIn("同一发送量榜单的第三名为“颜表立”。", sina["supports"])
        self.assertIn("47.7065万次也不是“颜表立”的发送次数；", sina["limitations"])
        self.assertEqual(self.refs["early-src-high-energy-annual18-rank"]["claims"], ["date"])
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_dated_attestation_and_rank_do_not_fill_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2015年5月6日的17173游戏文章已使用并解释“颜表立”，用拳皇赛事的海蓝色弹幕举例。同年11月的首映观后文将B站用法与《RWBY》联系起来；2015年8月的《RWBY》站内稿件现页也有该标签。2018-12-27公布的B站年度弹幕数量榜把“颜表立”列第三。标2020年7月的B站文章现正文又用该词讨论对雷姆的支持。")
        self.assertEqual(self.entry["meaning"], "“颜色表明立场”的缩写。观众选择与所支持角色相应的弹幕颜色，例如角色的发色、服饰色或约定的应援色，在同一画面上表示支持。")
        self.assertEqual(self.entry["notes"], "2018-12-27记录年度榜发布；2015年文章先已有明确用字。《RWBY》与拳皇是早期文字所述场景，现行稿件标签不等于早期弹幕或标注日，词形首见和首次发送仍未定位。")
        self.assertEqual(self.entry["aliases"], ["颜色表明立场"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]},
                         {"early-src-high-energy-annual18-rank", "mid-src-annual18"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-face-position", "partial", ["origin"], "unknown"))
        for cell in result["cells"]:
            self.assertNotIn("mid-face-position", cell["date_supported_entry_ids"])
            self.assertNotIn("mid-face-position", cell["dated_but_not_full_supported_ids"])

    def test_shared_annual_sources_keep_independent_consumers_and_rights(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in ("mid-src-annual18", "mid-src-2018-danmu-ifanr"):
            with self.subTest(source_id=sid):
                consumers = {e["id"] for e in self.entries if any(ref["source_id"] == sid for ref in e["evidence"])}
                self.assertTrue({"mid-take-photo", self.entry["id"]} <= consumers)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class InterestingWomanEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-interesting-woman")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_manga_tv_preview_and_chinese_use_keep_separate_timestamps(self):
        rows = (
            ("mid-src-interesting-woman-webnewtype-screening", "https://webnewtype.com/report/anime/196827.html", "full",
             "先行上映会报道记2019年6月30日放映了第1话和第2话，电视动画于7月5日开播。",
             "报道确认活动发生与实际放映集数；不转录现场版本台词，也不把它当作漫画初刊或中文用法的日期。", ["date"]),
            ("mid-src-interesting-woman-kadokawa-v3", "https://www.kadokawa.co.jp/product/321701000426/", "metadata",
             "KADOKAWA书目列ビーノ《女子高生の無駄づかい》第3卷，标纸版及电子版2017年5月10日发行。",
             "这是单行本书目日期，不能替代漫画章节连载日、画格原话或中文首次写法。", ["origin"]),
            ("mid-src-interesting-woman-anime-official", "https://jyoshimuda.com/news.html?id=n004", "full",
             "动画官网新闻标第1话《すごい》，公布2019年7月5日起电视播出；另公布同年6月30日先行上映活动。",
             "官网排播与活动预告不是逐字台本，不能把7月5日当作早于试映、漫画或所有平台的初次出现。", ["date", "origin"]),
            ("mid-src-interesting-woman-akazaki", "https://webnewtype.com/report/cast/196824.html", "full",
             "WebNewtype于2019年7月10日刊出的访谈中，田中望声优赤﨑千夏说动画第1话后半反复出现“おもしれー女”；编注指原漫画第3卷的“かれし”一章。",
             "动画段落与用字来自声优描述，卷内章名来自编辑注；不以访谈校对漫画画格、章节初刊或中文首用。", ["meaning", "origin"]),
            ("mid-src-interesting-woman-acgx", "https://www.jiemian.com/article/3437477.html", "full",
             "2019年8月23日ACGx评论写“真是个有趣的女人”，说明田中望想象不同男子因她的非常规举动心动，并记录以《恋与制作人》和《明日方舟》角色替换的二创例子。",
             "用作者写下的中文词形、叙事解释和所举作品，不把文中弹幕刷屏说法当单条记录或翻译首发，不以不同转载页构成多重证据。", ["meaning"]),
            ("mid-src-interesting-woman-bili-arknights", "https://www.bilibili.com/video/BV14t411F7aq/", "metadata",
             "B站公开索引列2019年8月2日的稿件《〖明日方舟〗有趣的女人》，现简介把《明日方舟》和《女高中生的虚度日常》分别列作游戏和动漫素材。",
             "只采题名、稿件日期和索引简介；不确认视频画面、简介写入时间或该类型的首次站内投稿。", ["platform_usage"]),
            ("mid-src-interesting-woman-bili-essay", "https://www.bilibili.com/opus/371977007155469761", "full",
             "B站专栏现正文列《女高中生的虚度日常》时直接用“有趣的女人水陆两栖”，页头标编辑于2020年7月29日。",
             "取署名文章的完整短语用例；编辑标记不等于发布日期、初次写入日期或原动画字幕。", ["meaning", "platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_tv_and_screening_dates_do_not_become_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "KADOKAWA书目标《女子高生的虚度日常》第3卷于2017年5月10日发行；WebNewtype访谈的编注把日语桥段关联到该卷“かれし”一章。田中望声优赤﨑千夏在访谈中说，动画第1话后半反复出现“おもしれー女”。第1话和第2话于2019年6月30日先行上映，动画于7月5日开始电视播出。同年8月有B站游戏二创的索引题名；ACGx写出“真是个有趣的女人”并记录角色替换的用法。B站一篇标于2020年7月编辑的专栏现文使用完整中文短式。")
        self.assertEqual(self.entry["meaning"], "戏仿恋爱故事里因对方的意外举动而突然着迷的口吻。《女高中生的虚度日常》里，田中望想象不同男子对她动心时都用相近的评语，形成重复和反差；后来也被借作角色调侃。")
        self.assertEqual(self.entry["notes"], "漫画单行本、动画先行上映、电视开播与中文二创分别计时。该作是可定位的固定桥段；日语说法或中文梗义的首见，以及B站最早发送记录均未定位。")
        self.assertEqual(self.entry["aliases"], ["おもしれー女","真是个有趣的女人"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]},
                         {"mid-src-interesting-woman-anime-official", "mid-src-interesting-woman-webnewtype-screening"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-interesting-woman", "partial", [], "unknown"))
        self.assertFalse(any("mid-interesting-woman" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_old_collection_can_still_serve_its_other_entries(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        shared = "mid-src-acg19"
        consumers = {e["id"] for e in self.entries if any(ref["source_id"] == shared for ref in e["evidence"])}
        self.assertNotIn(self.entry["id"], consumers)
        self.assertEqual(bool(consumers), shared in self.sources)
        self.assertEqual(bool(consumers), shared in rights)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class OrangeYuriEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-orange-yuri")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_work_lexical_examples_and_two_platform_tiers_do_not_mix(self):
        rows = (
            ("mid-src-orange-yuri-happinet", "https://happinet-p.com/jp3/releases/BIBA-3251", "full",
             "发行目录记《citrus》改编自サブロウタ在一迅社《コミック百合姫》的连载，并列2018年1月6日从AT-X开始播出。",
             "原作和日本动画排播只说明作品背景，不证明中文词形、弹幕或原作中的逐字说法。", ["origin"]),
            ("mid-src-orange-yuri-sina-2018", "https://k.sina.cn/article_6420820866_17eb5f3820010052yd.html", "full",
             "新浪页面标2018年2月23日，文章以“橘里橘气”指《citrus》及其他动画中被读作百合的氛围，并将“橘势稳定”等谐音列为扩展用法。",
             "2月23日是现页标示日，不是动画播放、创词或弹幕发送日期；文中构词来源说是作者解释，不是可核首帖。", ["meaning", "date", "origin"]),
            ("mid-src-orange-yuri-acgx-2018", "https://www.jiemian.com/article/1987443.html", "full",
             "2018年3月13日的ACGx文章同时记载《Citrus》观众以同一短语称作品或其他同类配对，并由作者把它用于对联名香水的自我调侃。",
             "保留文中直接用字和可区分的语境；不把作者对所有弹幕、受众或国产译词的概括当成普遍规律。", ["meaning"]),
            ("mid-src-orange-yuri-bili-cantonese", "https://www.bilibili.com/video/BV1pW411s7YG/", "metadata",
             "B站BV1pW411s7YG页面标2018年3月11日21:18:02；作者在现简介里称《citrus》为“橘里橘气的百合番”，并自述为粤语配音。",
             "只记可见题名、稿件日期、简介和改编自述，不播放也不从投稿日推定现简介写入时刻或改编授权。", ["platform_usage"]),
            ("mid-src-orange-yuri-bangumi-2019", "https://bgm.tv/group/topic/351635", "full",
             "2019年7月18日的社区原帖以完整词形讨论不同节目中的刷词现象，有发帖者表示反复使用会打断观看体验。",
             "仅采该贴的公开用字与发帖者感受，不概括全部观众，也不当作2018年的平台发送或热度统计。", ["meaning"]),
            ("mid-src-orange-yuri-bili-essay", "https://www.bilibili.com/opus/563271972893714928", "full",
             "B站专栏现题名直接使用短式“橘气”；正文又以全式“橘里橘气”讨论女性角色之间的感情与观众用语。",
             "取作者撰文所用词形；作者回忆的屏幕弹幕不是可定位原记录，短式题名也不提供初次写入日。", ["meaning", "platform_usage"]),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_chinese_text_and_bilibili_metadata_do_not_supply_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "发行方资料列《citrus》从2018年1月6日开始在日本播出。页面标2月23日的中文文章用“橘里橘气”描述该作及其他动画的百合氛围，3月ACGx又记录观众称呼和香水报道中的双关。一条页面标3月11日的B站粤配稿件，其现简介直接用完整词形；后来的站内专栏以“橘气”和“橘里橘气”讨论多部作品。2019年Bangumi原帖记录了观众对刷词的不同感受。")
        self.assertEqual(self.entry["meaning"], "ACG观众对女性角色间被读作亲密、暧昧或恋爱的氛围所作的调侃；“橘气”是相近短式。它表达观众的解读，不等于作品已确认角色关系。")
        self.assertEqual(self.entry["notes"], "2018-02-23是所列中文文章的现页日期；日本电视排播、B站稿件日期及其现简介分开。《citrus》属于同期文章明确联系的流行语境，最早中文原帖或弹幕、发送时刻和字幕版本仍未定位。")
        self.assertEqual(self.entry["aliases"], ["橘气"])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"mid-src-orange-yuri-sina-2018"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-orange-yuri", "partial", [], "unknown"))
        self.assertFalse(any("mid-orange-yuri" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_shared_retrospective_remains_available_while_other_entries_use_it(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        shared = "mid-src-index20"
        consumers = {e["id"] for e in self.entries if any(ref["source_id"] == shared for ref in e["evidence"])}
        self.assertNotIn(self.entry["id"], consumers)
        self.assertEqual(bool(consumers), shared in self.sources)
        self.assertEqual(bool(consumers), shared in rights)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class ThanksTreatEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue
        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(item for item in cls.entries if item["id"] == "mid-thanks-treat")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_episode_locator_visible_examples_and_annual_list_are_bounded(self):
        rows = (
            ("mid-src-thanks-yicai-2018", "https://www.yicai.com/news/100003281.html", "full",
             "第一财经APP页面标2018年7月28日，引述B站副董事长称“多谢款待”是当时《人生一串》弹幕中出现频次最高的一条，并记第一季末集旁白回应片尾弹幕。",
             "日期属于报道载体；文中弹幕总量不是该短语的独立计数，节目内流行不等于这句餐后致谢的创词或首次发送。", ["meaning", "date"]),
            ("mid-src-thanks-bili-player-demo", "https://static.ucloud.cn/9e53521b2b86413180ce786add891e29.pdf#page=16", "full",
             "封面署名哔哩哔哩唐君行的演示文档第16页，画面直接展示多条“多谢款待”；同页列《人生一串》第六集、ep234533及进度条提示“36:19 - 弹幕密集”。",
             "图上的36:19是进度条内容位置，不是弹幕的发送或截图时间；保留文字定位与短语，不收录截图、画面或用户数据。", ["platform_usage"]),
            ("mid-src-thanks-xinhua-season2", "https://www.cac.gov.cn/2019-08/21/c_1124898818.htm", "full",
             "中国网信网2019年8月21日刊载新华社8月20日电，报道《人生一串2》片尾复用“多谢款待”，并引述导演陈英杰对这种观众回应的感受。",
             "新闻网刊载日、电头日期、片尾位置和弹幕发送是不同信息；第二季案例不替代第一季出现的证据。", ["meaning"]),
            ("mid-src-thanks-bili-dance-2022", "https://www.bilibili.com/opus/674908588222709792", "full",
             "B站页面标2022年6月23日，舞蹈稿件盘点直接以“多谢款待”为题首；所列统计区间为6月15日至16日。",
             "仅证明短语进入非美食的站内文章标题；不把统计区间当作文章发布时间，也不据标题推断观众的弹幕原条。", ["platform_usage"]),
        )
        shared_notes = (
            ("mid-src-annual18", "当年榜单入选为后续传播旁证；同一报道中的总量与“真实”次数均不属于本词。"),
            ("mid-src-2018-danmu-huxiu", "采用共用来源关于美食纪录片片尾借用致谢语的释义，不认作首创或弹幕原件。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared_notes})
        for sid, note in shared_notes:
            claims = ["date"] if sid == "mid-src-annual18" else ["meaning"]
            self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, url, access, supports, limits, claims in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual(self.refs[sid]["claims"], claims)

    def test_report_and_annual_list_do_not_supply_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "页面标2018年7月28日的第一财经报道引述B站人员，称“多谢款待”是当时《人生一串》中出现频次最高的弹幕；报道另记第一季片尾的旁白回应。署名B站的演示文档展示《人生一串》第6集画面中的完整词形，36:19是播放位置。2018年12月年度弹幕榜也收录完整词形。新华社2019年报道《人生一串2》片尾延续这个用法；一篇B站页面标于2022年6月的舞区稿件盘点把它放在标题开头。")
        self.assertEqual(self.entry["meaning"], "借餐后的致谢语，表达看完视频的满足和对创作者的感谢。《人生一串》等美食纪录片的片尾是可定位的用例，后来也可作为其他内容的回应或标题。")
        self.assertEqual(self.entry["notes"], "2018年7月28日是报道页面日期；《人生一串》和《人生一串2》是先后两个节目用例。演示中的36:19是播放位置，不能确定单条弹幕的发送时间或画面采集日期。旁白回应是另一个表达，年度入榜与节目中的出现频次各有范围。致谢语首用与最早站内用例仍待定位。")
        self.assertEqual(self.entry["aliases"], [])
        self.assertEqual({s for s,r in self.refs.items() if "date" in r["claims"]}, {"mid-src-annual18", "mid-src-thanks-yicai-2018"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-thanks-treat", "partial", ["origin"], "unknown"))
        self.assertFalse(any("mid-thanks-treat" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_existing_shared_sources_and_new_registration_rights_are_independent(self):
        ledger = ROOT/"references"/"rights.json"
        rights = {r["source_id"]:r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in ("mid-src-annual18","mid-src-2018-danmu-huxiu"):
            with self.subTest(source_id=sid):
                users = {e["id"] for e in self.entries if any(r["source_id"]==sid for r in e["evidence"])}
                self.assertTrue({"mid-battle-song","mid-thanks-treat"} <= users)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class AbaInterjectionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-aba")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_native_writing_and_attributed_recollection_are_distinct(self):
        rows = (
            ("mid-src-aba-cyol-2020", "https://zqb.cyol.com/html/2020-08/03/nw.D110000zgqnb_20200803_1-08.htm",
             "《中国青年报》2020年8月3日第08版报道记录三叠式“阿巴阿巴阿巴”的朋友间用例，受访者谈到自嘲和表达无话可答。",
             "刊日属于报道；只采用受访者描述的交际用法，不以她回忆的交谈推定第一次使用的时间或人物。",
             ["meaning","date"], "纸版的三叠式和所描述的自嘲、无话可答有别于双叠式原帖。"),
            ("mid-src-aba-v2ex-2020", "https://www.v2ex.com/t/720441",
             "原帖第27楼页面标2020-11-05 09:31:07 +08:00，以“阿巴阿巴”开头回应楼主写的段子。",
             "采用论坛第27楼的文字与时间；主帖日期、其他回复及发帖人资料与该项用例无关。",
             ["meaning","date"], "直接核对双叠式回复；2020年11月5日是该楼时间，不用主楼日期替代。"),
            ("mid-src-aba-bili-2022", "https://www.bilibili.com/opus/720615759189901333",
             "B站页面标2022年10月24日；同人小说推荐的作者在正文用“阿巴阿巴”调侃自己不知道相关作品的剧情。",
             "只证明作者现文的自嘲用法；页面日期不等于该句写入时间，也不是弹幕原始记录。",
             ["meaning","platform_usage"], "双叠式见于站内作者正文，不是其所推荐作品的引文。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows})
        for sid, url, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["source_type"], source["access_level"]),
                                 (url, "primary", "full"))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_early_public_use_and_modern_site_usage_do_not_choose_an_origin(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2020年8月3日《中国青年报》刊载的访问记录了朋友间三叠式的交流、自嘲和无话可答。V2EX第27楼的2020年11月5日回复用双叠式开头，接着评论楼主写的段子。标2022年10月24日的B站同人推荐专栏在正文用双叠式调侃自己。")
        self.assertEqual(self.entry["meaning"], "用重复的拟声词表现一时说不出话、不知如何回应，也可用来自嘲或装糊涂。双叠式“阿巴阿巴”和三叠式“阿巴阿巴阿巴”都有文字用例。")
        self.assertEqual(self.entry["notes"], "《中国青年报》的刊日、V2EX第27楼的时间和B站专栏的页面日期分别属于各自材料。三叠式见于报道所记的交谈，双叠式见于论坛和后续专栏现文；写法首用和传入路径仍待定位。")
        self.assertEqual(self.entry["aliases"], ["阿巴","阿巴阿巴阿巴"])
        self.assertEqual(self.entry["sensitivity"], ["残障冒犯风险"])
        self.assertEqual(self.entry["usage"]["avoid"], ["不模拟残障者取乐，不据模因推断任何人的健康状况。"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-aba", "partial", ["origin"], "unknown"))
        self.assertFalse(any("mid-aba" in c["date_supported_entry_ids"] for c in result["cells"]))

    def test_new_sources_are_links_and_shared_old_article_is_unchanged_in_scope(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        shared = "mid-src-game20"
        users = {e["id"] for e in self.entries if any(r["source_id"] == shared for r in e["evidence"])}
        self.assertTrue(users)
        self.assertNotIn("mid-aba", users)
        self.assertIn(shared, rights)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class AsExpectedMeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-as-expected-me")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_original_text_displayed_metadata_and_media_attribution_stay_separate(self):
        rows = (
            ("mid-src-expected-me-jjwxc-2017", "https://wap.jjwxc.net/book2/3370159/6", "full",
             "晋江章节页标题标最新更新为2017-10-12；第6章现文中，人物为弟弟的表现得意，用独立句“不愧是我”夸自己。",
             "日期只据网页所标最新更新，所采为章节现文的独立句，不把普通自夸句解释成后来表情包的首发。",
             ["meaning"], "把文学现文中的自夸独立句与具体同人表情包分开。"),
            ("mid-src-expected-me-bili-fan-2019", "https://www.bilibili.com/video/BV1qt411n7cv/", "metadata",
             "站方索引在题名中显示“不愧是我”，稿件标2019-07-20；索引所列作者简介说自己没有找到原梗出处而做了整理。",
             "仅采索引所见题名、稿件时间与作者说明；稿件时间不等于题名或简介写入时刻，作者二次整理不代替源片。",
             ["platform_usage"], "索引中的题名、稿件时间与作者说明用来辨别二次整理，不算早期片段原件。"),
            ("mid-src-expected-me-mnw-2019", "https://www.mnw.cn/tv/guonei/2185377.html", "full",
             "闽南网转载页标2019年8月2日；正文谈王一博表情包，并把中文配字归为粉丝对《陪你到世界之巅》剧组相关片段中英文自指的处理。",
             "8月2日为转载页标示日期。只确认报道讲述的表情包流传和归因，不把传述核定为原声、首次配字或日常句式来源。",
             ["meaning","date"], "报道归因与原片不是同一证据；仅以2019年支撑所记表情包已在流传。"),
            ("mid-src-expected-me-mgtv-interview", "https://w.mgtv.com/b/329692/6905510.html?lang=zh-cn", "metadata",
             "芒果TV片目现标题用“不愧是我”介绍王一博与其角色季向空相关的采访。",
             "标题是频道编辑文案；所能定位的是季向空采访片目，而非报道所说的剧组摩托片段、原声或采访日期。",
             ["meaning"], "原方采访标题是媒体文案用法，不与表情包的据传素材合为一条。"),
            ("mid-src-expected-me-bili-captions-2020", "https://www.bilibili.com/opus/359892468130456408", "full",
             "B站页面标2020年2月25日；作者整理另一创作者相关表情用法，在复活篇正文添加独立一行“不愧是我！”。",
             "仅采用专栏现行文字，不读取或收录图像；标题讨论对象不是王一博，不能据这条配文确定某张图的原始来源。",
             ["meaning","platform_usage"], "站内现文可直接看到独立配字，不沿用原表情包人物归因。"),
            ("mid-src-expected-me-bili-author-2022", "https://www.bilibili.com/opus/688672287672500294", "full",
             "B站页面标2022年7月30日；作者在篇末说明改了原本较伤感的情节走向，用“不愧是我”调侃自己的选择。",
             "仅采用作者现行附言的短句，不把二创叙事归为游戏文案；页面日期不表示这句附言的写入时刻。",
             ["meaning","platform_usage"], "借自夸语气调侃自己的创作选择。"),
        )
        annual = "mid-src-memes19"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {annual})
        self.assertEqual((self.refs[annual]["claims"], self.refs[annual]["note"]),
                         (["meaning"], "2020年1月11日所见转载页称1月9日发布的2019年度流行梗有此项；与同文所列2019年度弹幕AWSL分开。"))
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_bounded_date_support_and_different_meaning_contexts(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "晋江一部同人小说第六章页面标2017年10月12日更新，现文把“不愧是我”作为独立的自夸句。站方索引收有标2019年7月20日投稿的王一博同人稿件；闽南网2019年8月2日转载的文章已讨论其表情包，并把配字归为粉丝对英文自指的处理。其后有关2019年度流行梗的报道记录其入围，2020和2022年的B站作者正文也有别的作品语境。")
        self.assertEqual(self.entry["meaning"], "用“不愧是我”夸赞自己，有时也借自夸的语气调侃失误或改动。2019年还出现了以这句话配字的王一博表情包；表情包和普通句式是两种材料。")
        self.assertEqual(self.entry["notes"], "2019年报道记录表情包流传，2017年是晋江章节所标更新年，自夸句见于章节现文。剧组花絮的原始字幕及最早配图未定位，芒果TV片目是季向空采访的频道题名。")
        self.assertEqual(self.entry["aliases"], [])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"mid-src-expected-me-mnw-2019"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-as-expected-me", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-as-expected-me" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_annual_report_remains_shared_without_relicensing_third_party_works(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        shared = "mid-src-memes19"
        users = {e["id"] for e in self.entries if any(r["source_id"] == shared for r in e["evidence"])}
        self.assertTrue({"mid-as-expected-me", "mid-peach", "mid-pan"} <= users)
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class AwslEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-awsl")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_original_replies_author_text_and_annual_figures_are_distinct(self):
        rows = (
            ("mid-src-awsl-bangumi-2019", "https://bangumi.tv/group/topic/349528", "full",
             "Bangumi回帖#62页面标2019-02-01 01:27，把“awsl”列作拼音首字母缩写；随后2020年1月25日的#62-6明确讨论“啊，我死了”和“阿伟死了”两种写法。",
             "只采用对应两则回帖的词形与其各自时间；同一主题有后续回复，不按主题开帖日或前一楼时间来给它们定年。",
             ["meaning","date"], "2019年2月的缩写与2020年明说两种写法的回复分开，不把后者倒推到2019年2月。"),
            ("mid-src-awsl-bili-hanfu-2019", "https://www.bilibili.com/opus/324617467938709040", "full",
             "B站汉服推荐文章页面标2019年11月22日，标题用“awsl”，现正文也把这一小写形式用在对模特的赞叹。",
             "只采用作者正文和现题中的词形；展示配图未使用，也不把页面日期当作弹幕发送或具体字句写入的时刻。",
             ["meaning","platform_usage"], "直接见作者在非虚拟主播的汉服推荐语境用这个词。"),
            ("mid-src-awsl-cnr-2019", "https://tech.cnr.cn/techgd/20191204/t20191204_524884520.shtml", "full",
             "央广网2019年12月4日报道B站发布2019年度弹幕“AWSL”，在超14亿条弹幕中该词有3,296,443次；正文还列“阿伟死了”是衍生解读。",
             "两项计数分别为报道所载全站总量与单词发送量，不指人数，也不提供该词的首发时间或弹幕原条。",
             ["meaning","date"], "12月4日是年度结果的公开节点，统计与词义溯源是不同命题。"),
            ("mid-src-awsl-acgx-2019", "https://www.jiemian.com/article/3747639.html", "full",
             "标2019年12月4日的ACGx文章回顾物述有栖相关视频中的早期汉字写法、随后虚拟主播圈的缩写传播，并把“阿伟死了”介绍为改写。",
             "回顾将较早用法归给网络考据及圈层观察，没有定位可复核的首条弹幕或原始发送时间；汉字式、缩写、再解读分别记录。",
             ["meaning"], "只采对不同写法和使用圈层的归属叙述，不把Vtuber或某部动画确定为首创。"),
        )
        annual = "mid-src-annual19"
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {annual})
        self.assertEqual((self.refs[annual]["claims"], self.refs[annual]["note"]),
                         (["meaning"], "共用的同期榜单报道支持释义和多个改写；直接站内文字和两类数量分别另有来源。"))
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_dated_use_and_annual_results_do_not_supply_an_origin_date(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2019年2月1日的Bangumi讨论已用“awsl”作为拼音首字母缩写的例子；标11月22日的B站汉服推荐把它写进标题和作者正文。12月4日B站年度弹幕公布，央广网记“AWSL”获年度弹幕、发送3,296,443次。同期ACGx文章回顾了虚拟主播圈的汉字用例与缩写扩散，早期圈层传播是作者转述。")
        self.assertEqual(self.entry["meaning"], "“啊我死了”的拼音首字母缩写，通常夸张地表达对可爱、惊喜或喜爱事物的强烈反应。“阿伟死了”是套用同组首字母的改写。")
        self.assertEqual(self.entry["notes"], "2019年的公开文字用例和年度结果支持当时已经使用并走红；“阿伟死了”是同一缩写的改写。媒体回顾所说的2018年弹幕尚无可定位的原条或发送时间，跨圈传播的具体路径也有待核对。")
        self.assertEqual(self.entry["aliases"], ["awsl","啊我死了","阿伟死了"])
        self.assertEqual({sid for sid, ref in self.refs.items() if "date" in ref["claims"]},
                         {"mid-src-awsl-bangumi-2019", "mid-src-awsl-cnr-2019"})
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-awsl", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-awsl" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_link_rights_remain_with_the_original_publishers(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class DreamCrossoverEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-dream-crossover")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-dream-bili-arknights-2019", "https://www.bilibili.com/video/BV1bJ411r7yE/", "metadata",
             "站方当前索引以“梦幻联动”标识一条《明日方舟》与《碧蓝航线》同人绘画稿，显示2019-12-14投稿；简介以玩笑介绍假想联动干员。",
             "采用现存索引所示题名、简介和稿件日期；题名、简介的首次写入不由投稿日决定，粉丝作品不代表官方联动。",
             ["platform_usage"], "只记录索引里用户的同人创作用词，不以假想干员证明游戏实际发行。"),
            ("mid-src-dream-ifeng-esports-2020", "https://i.ifeng.com/c/7zL9AKIg4Ff", "full",
             "凤凰网刊体育产业生态圈2020年8月29日文章，记录御坂美琴作为名誉选手的正式跨界合作，并转述评论用“梦幻联动”形容。",
             "刊日是报道页面日期；人物是动漫角色、名义为名誉选手，正文转引的泛称不是可定位的评论原条或确定发送时间。",
             ["meaning","date"], "实际合作与网友措辞各有明确归属，不当作B站创造该短语。"),
            ("mid-src-dream-jjwxc-2020", "https://wap.jjwxc.net/book2/5234363/1", "full",
             "晋江第1章页面标最新更新为2020-10-14，作品现题用“梦幻联动”，第一章标题把四字逐字分写。",
             "这里是同人章节现文与所标更新日期；小说的虚构事件不认作互动游戏已经发行或已获官方授权。",
             ["meaning"], "真实作者用语指跨作品想象，而非联动项目官方新闻。"),
            ("mid-src-dream-bili-math-2021", "https://www.bilibili.com/opus/489267208183198997", "full",
             "B站专栏页面标2021年2月8日，作者把“梦幻联动”置于标题，用它概括读书时发现的数学教育文献间联系。",
             "标题与正文是作者对内容的比较，不能据此推出出版社、作者之间有正式合作。",
             ["meaning","platform_usage"], "实际站内作者用语不局限于游戏或娱乐。"),
            ("mid-src-dream-thepaper-culture-2022", "https://www.thepaper.cn/newsDetail_forward_19563413", "full",
             "标2022年8月22日的政务稿题名和正文均用“梦幻联动”，说明《梦幻西游》与连云港花果山景区开展的跨界合作。",
             "只记该新闻发布和文旅合作的语境，不由新闻标题推定词语首用，也不推定合作启动或权益签订的精确日期。",
             ["meaning"], "地方公开文旅报道使用该词描述实际的跨行业联动。"),
        )
        shared = (
            ("mid-src-lol20", ["meaning","date"], "品玩11月2日的报道转录一位B站用户对古筝演奏电竞主题曲的留言；没有给出留言原条或发送时刻。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "标2019年12月14日投稿的B站绘画稿件索引题名已可见“梦幻联动”，作者简介用玩笑介绍假想跨游戏角色。2020年8月29日的体育报道转录了动漫角色与战队正式合作时的评论，11月2日品玩文章另转录一位用户对墨韵古筝版电竞主题曲的留言。2021年B站数学读书笔记把它用于不同书目间的联系；2022年政务稿用它描述游戏与现实景区的正式合作。")
        self.assertEqual(self.entry["meaning"], "把原本分属不同作品、圈子或领域的元素放在一起，由此产生惊喜。可指正式的跨界合作，也可形容粉丝创作的虚构联动，或两件事意外相似。")
        self.assertEqual(self.entry["notes"], "2019年稿件索引的投稿时间和现存题名、简介分别记录。品玩所引的是一位用户的留言，未定位到原评论或发送时刻。粉丝想象、事物间巧合和正式合作是不同用法，短语首用仍待定位。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-dream-crossover", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-dream-crossover" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class ExcellentInterjectionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-excellent")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-excellent-hlm-ch28", "https://www.shidianguji.com/book/SWX0009/chapter/1kzxtljtdx3ck", "full",
             "识典古籍的《红楼梦》第二十八回写席间众人拍手说“妙啊”，赞同提出的新酒令。",
             "只采用当前古籍整理文本所见的赞许用词，不给原版确定刊刻或措辞写入时间，也不主张该回是网络用语的传播来源。",
             ["meaning"], "早于网络的日常赞叹举例；古籍词形与2019年弹幕统计是不同材料。"),
            ("mid-src-excellent-bili-editor-2018", "https://www.bilibili.com/opus/116048405725286135", "full",
             "B站页面标2018年5月9日，作者团队的“点评”栏目使用“这句话妙啊”作为对选取内容的评语。",
             "现文可见署名点评；原来选取的评论图及各条发送时间不是本项证据。",
             ["meaning","platform_usage"], "在平台作者专栏的编辑点评中直接使用，不把所点评的原条或截图复作证据。"),
            ("mid-src-excellent-bili-liz-2018", "https://www.bilibili.com/opus/199517916849465866", "full",
             "B站页面标2018年12月20日，作者正文用“妙啊”赞叹《利兹与青鸟》用一个故事说明另一个故事的叙事结构。",
             "只采用作者现文文字；不把截图作为证据，也不认作影片台词、弹幕或词语首见。",
             ["meaning","platform_usage"], "真实站内作者正文的赞叹语境。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "IT之家2019年12月4日同期报道将“妙啊”列入年度十大热词；获年度弹幕及3,296,443次的是AWSL，不是本词。"),
            ("mid-src-2019-danmu-lens", ["meaning"], "标2019年12月5日的Lens文章解释赞叹出人意料而合理的设计，也可带礼貌应和和简单敷衍；不是可定位的弹幕原条。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "识典古籍所载《红楼梦》第二十八回已以“妙啊”写众人对席间酒令提议的赞许。标2018年5月和12月的B站专栏分别用它点评一句话和一部动画的叙事安排。2019年12月4日的同期报道把它列为B站年度十大弹幕之一；12月5日Lens文章另解释了这个表达可带简单敷衍的语气。")
        self.assertEqual(self.entry["meaning"], "感叹设计或处理办法巧妙，例如伏笔呼应、故事结构或说话机智；在特定情境下，也可用来简短应和，礼貌地表示赞许而不作深入评价。")
        self.assertEqual(self.entry["notes"], "古典对白与网络使用分别记录。两篇2018年专栏的页面时间不是原评论或弹幕的时间，年度入选也不是短语的创用节点。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-excellent", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-excellent" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class ForgiveMemeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-forgive")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-forgive-huxiu-2017", "https://www.huxiu.com/article/191753.html", "full",
             "虎嗅标2017年4月24日的文章以“当然是选择原谅他”为题名的一部分，借玩笑口吻写微软推出ARM架构电脑对英特尔的影响。",
             "题名是作者的拟人化表达，不作为英特尔人员原话或该句首见，报道不涉及私人关系案例。",
             ["meaning","date"], "精确日期属于已读文章；这是感情题材之外的早期书面借用。"),
            ("mid-src-forgive-sina-esports-2017", "https://dj.sina.com.cn/article/fyeycfp9343263.shtml", "full",
             "新浪电竞页面标2017年5月8日，游戏文章标题使用“当然是选择原谅她啊”，正文展示转到游戏语境的“当然是选择原谅他啊”。",
             "仅记录同一载体实际出现的两种写法与页面日期，不用此文给视频、歌词或两个变体排创作先后。",
             ["meaning","date"], "标题的‘她’式与正文的‘他’式来自同一篇文章，不能合并成两个首见事件。"),
            ("mid-src-forgive-acfun-cover-2017", "https://m.acfun.cn/v/?ac=3692920", "metadata",
             "AcFun ac3692920页面标2017年5月12日，现题作“当然是选择原谅他”，简介把原唱和翻唱分开列名。",
             "只采用题名、页面投稿时间和署名；其翻唱标记不授权收录歌曲，不将翻唱说成该短语或原曲的创作。",
             ["meaning"], "这是具原唱、翻唱两栏的作品登记，提供跨站传播与精确人称。"),
            ("mid-src-forgive-bili-animation-2017", "https://www.bilibili.com/video/BV1tx411a7xs/", "metadata",
             "B站视频对象BV1tx411a7xs现题把完整‘他’式与动画场景盘点并列，站方页标2017年6月7日投稿。",
             "只采稿件元数据；投稿日不证明题名写入日，也不据题名判断片中台词或弹幕。",
             ["platform_usage"], "用户题名中的动画用法与片中对白、观众原条分别处理。"),
            ("mid-src-forgive-jiemian-2018", "https://www.jiemian.com/article/2015626.html", "full",
             "界面新闻2018年3月27日文章分别记录“当然是选择原谅TA”以及商品以“原谅色”“原谅绿”命名的现象。",
             "采用报道中的表达和营销语境；不把颜色词登记为整句的同义词，不从颜色推断现实中的关系。",
             ["meaning"], "同一报道把完整口语句与相关的商品命名分开。"),
            ("mid-src-forgive-bili-folklore-2025", "https://www.bilibili.com/opus/1104542765400719400", "full",
             "B站页面标编辑于2025年8月24日；作者在讲述处容传说时，把“当然是选择原谅他”用作自己的当代概括。",
             "只采专栏作者现行用字，不把现行措辞当传统文献引语，也不据编辑时间确定句子写入时刻。",
             ["meaning","platform_usage"], "直接站内作者用法，只索引现代概括短句，不把民俗故事当模因首出。"),
        )
        shared = (
            ("mid-src-annual17", ["date"], "2017年12月20日政务转载说本句与另一项紧随年度弹幕“囍”；218,062次属于“囍”，并非本句。"),
            ("mid-src-2017-danmu-yys", ["meaning"], "2018年1月2日新浪页所载游研社回顾中的感情语境为转述，直接站内文字另列。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2017年4月24日虎嗅已在科技报道标题借用“当然是选择原谅他”；同年5月8日新浪电竞标题与正文分别用“她”“他”式，5月12日AcFun翻唱和6月7日B站动画盘点的现题使用“他”式。12月20日成都高新转载的年度消息列它入选B站年度弹幕热词；2018年界面新闻另记相关绿色商品命名。此后B站作者亦将短句借作民俗故事的说法。")
        self.assertEqual(self.entry["meaning"], "借劝人原谅的口吻表示无奈、自嘲或调侃，常见于感情和虚构剧情，也可借用于别的分歧。“原谅色”或“原谅绿”是相关的颜色用语，与完整句式不是同义词。")
        self.assertEqual(self.entry["notes"], "2017年的同期报道记录两种人称，稿件发布日期、现题和翻唱署名分别记录。年度榜单和后来商品命名反映的用法不同，首用及各变体形成先后仍待定位。")
        self.assertEqual(self.entry["aliases"], ["选择原谅他","当然是选择原谅她"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-forgive", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-forgive" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class GoodGriefInterjectionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-good-grief")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-good-grief-jstage-1961", "https://www.jstage.jst.go.jp/article/chuugokugogaku1955/1961/116/1961_116_1/_pdf/-char/ja#page=2", "full",
             "緒方一男刊于1961年12月15日《中国语学》第116号的论文，PDF第2页（印刷页第2页）在解释一个例句时，将“好家伙”与“我的天”并举为感叹语。",
             "记录论文正文用于比较的现成感叹语；J-STAGE公开日2010年11月26日与纸刊日期不同，二者都不是词语创作时间。",
             ["meaning"], "原文以该词说明语气，不从所引用的旧小说倒推这一词形见于原作。"),
            ("mid-src-good-grief-moe-dict", "https://dict.revised.moe.edu.tw/dictView.jsp?ID=80915&la=0&powerMode=0", "full",
             "辞典把“好傢伙”分为对人戏谑称呼以及表示惊讶或感叹两个义项。",
             "只取词典公开义项的区分；词典的版本标题不是词条始用时间，也不把网络感叹都解释为指人。",
             ["meaning"], "当前条目讨论感叹式的网络使用，不把指人义混入。"),
            ("mid-src-good-grief-bili-dialogue-2018", "https://www.bilibili.com/opus/146435982246650238", "full",
             "B站页面标2018年7月30日，作者的同人小说现文用“好家伙”写人物得知开销时暗自惊叹。",
             "只取现文虚构人物的感叹，不当成交谈对白或现实当事人的发言；页面日期不指弹幕或具体写入时间。",
             ["meaning","platform_usage"], "2018页面承载站内作者写人物暗自惊叹的虚构描写。"),
            ("mid-src-good-grief-douban-review-2020", "https://music.douban.com/review/13075851/", "full",
             "豆瓣乐评页面标2020-12-23 08:51:14，标题用“我直接好家伙”回应评分，正文也用“好家伙”表达感叹。",
             "只取作者对评分与评论语境的用词，不以唱片发行日期为乐评题名日期，也不收录文中歌词。",
             ["meaning"], "直接明写加强式，能与早期普通感叹区分。"),
            ("mid-src-good-grief-bili-feather-2021", "https://www.bilibili.com/opus/496037408085658807", "full",
             "B站专栏页面标编辑于2021年3月14日；作者遇到图鉴未收录的幼鸟羽毛后，在正文用“好家伙，我直接当场好家伙”表达意外。",
             "词例只采作者现行辨识叙事，不把编辑日当成该句写入日或弹幕发送时刻，也不收录文章图片。",
             ["meaning","platform_usage"], "增加‘当场’的站内实证与乐评的无插入式并存。"),
        )
        shared = (
            ("mid-src-2020-language-cp", ["meaning","date"], "页头与正文均标2020年12月4日，发布说明列入十大网络用语并列相声的口头语境；未给出相声原始使用记录。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "1961年绪方一男的论文已把“好家伙”与“我的天”并举为感叹语。标2018年7月30日的B站同人专栏现文用它写人物暗自惊叹。2020年12月4日公布的十大网络用语收录此词，商务印书馆说明相声是常见口头场景；同月豆瓣乐评以“我直接好家伙”表达对评分的反应。2021年B站羽毛辨识文章现文出现“我直接当场好家伙”。")
        self.assertEqual(self.entry["meaning"], "“好家伙”在这里是表达惊讶、感叹或吐槽的感叹语，褒贬由上下文决定。“我直接好家伙”是加重惊讶语气的用法，也可连同句首再次说出“好家伙”。")
        self.assertEqual(self.entry["notes"], "1961是论文刊期，2018是B站页面所标日期，2020是年度网络用语公布年，分别记录释义、站内用字和传播。相声用法与普通感叹词的首见并非一回事。")
        self.assertEqual(self.entry["aliases"], ["我直接好家伙"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-good-grief", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-good-grief" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class HeartPiercedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-heart-pierced")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-heart-sina-game-2017", "https://games.sina.com.cn/wlyx/qqxwy/gl/2017-02-17/doc-ifyarrcc7585571.shtml", "full",
             "标2017年2月17日的新浪游戏解释“扎心了老铁”为被话语戳中痛处，文中把来路归到抽象TV相关贴吧。",
             "只采用同期解释和媒体归因；正文没有链接可以核对的贴吧初帖或直播时间。",
             ["meaning","date"], "当年直接写出完整词形；媒体的贴吧说法与其他报道对直播间的说法分别处理。"),
            ("mid-src-heart-bili-march-meta", "https://www.bilibili.com/video/BV1ux411C7dt/", "metadata",
             "站方稿件索引标2017-03-07，现行简介在一则搬运说明之后用“扎心了老铁”表达评论。",
             "只采公开索引所见简介和稿件日期；转载对象的原始说法、简介写入时刻和任何弹幕均不据此推定。",
             ["platform_usage"], "索引词例归简介撰写者，不归视频里的发言者。"),
            ("mid-src-heart-gzyouth-2017", "https://www.gzyouthnews.com/view/2991", "full",
             "《广州青年报》2017年7月6日A07版，用“扎心了，老铁！”作小标题，把倒序“老铁，扎心了”联系到斗鱼抽象TV，并举自我调侃的用法。",
             "报纸是当年的转述，不提供原弹幕可定位的记录，不凭报道先后排定正序或倒序最早。",
             ["meaning","date"], "倒序是正文写法，论坛与直播渠道不得合并为单一起源。"),
            ("mid-src-heart-bili-food-2017", "https://www.bilibili.com/opus/67409507417072039", "full",
             "B站美食文章页面标2017年12月29日，作者写朋友以“扎心了老铁”作为一款心形蛋糕的戏称。",
             "仅用现文记载的玩笑昵称，不把朋友的说法当门店正式商品名、原弹幕或首次称呼。",
             ["meaning","platform_usage"], "作者正文直接书写该词，说明可脱离直播吐槽作语言游戏。"),
        )
        shared = (
            ("mid-src-2017-publisher", ["meaning","date"], "商务印书馆页面标2017-12-19、正文说12月18日公布；正序形式为年度收录，文字说明称呼和诉苦语气。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2017年2月17日新浪游戏正文已解释“扎心了老铁”，把它归于抽象TV相关贴吧；同年7月6日《广州青年报》另把倒序“老铁，扎心了”联系到斗鱼同名直播间。两篇均为当年转述。商务印书馆2017年12月19日刊出的专稿列有完整词形，稿中记载国家语言资源监测与研究中心于12月18日发布名单。标2017年12月29日的B站美食文章现文也记录了短语被拿来给一款蛋糕起昵称。")
        self.assertEqual(self.entry["meaning"], "用“老铁”作熟人式的称呼，以“扎心”说对方的话或眼前的事触到痛处，常用于诉苦或自嘲。两部分可以互换顺序，在玩笑里也可借作称呼或配字。")
        self.assertEqual(self.entry["notes"], "同期报道所用的倒序形式、正式名单中的正序和B站专栏所记的蛋糕昵称是不同用例。两条社群说法均未定位原帖、原弹幕或发送时间。")
        self.assertEqual(self.entry["aliases"], ["扎心了老铁","老铁，扎心了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-heart-pierced", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-heart-pierced" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class HumanCopyEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-human-copy")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-copy-ncase-2017", "https://github.com/ncase/trust/blob/gh-pages/words.html", "full",
             "作者公开的英文游戏文字稿自署2017年7月，角色段称Copycat从合作开始，此后模仿对方上一轮的选择。",
             "仅核英文原作里的规则和自署时间；角色机制不等于中文流行语，不能把功能发布日期移给整句。",
             ["meaning"], "英文原作支持可核的类比对象，不是中文词形的原始发送记录。"),
            ("mid-src-copy-neu-2018", "https://www.sohu.com/a/270517789_210346", "full",
             "2018年10月22日东北大学团委账号的文章正文写出“人类的本质是复读机”与“人类的本质就是复读机”，用QQ群聊里的同句跟说举例。",
             "是作者的同期用词与社群解释；文中把来路归于QQ群功能，不提供该功能或完整口号各自的首发记录。",
             ["meaning","date"], "精确刊日属于该篇正文，两种完整句式均可复核。"),
            ("mid-src-copy-dianshu-2018", "https://www.sohu.com/a/271273020_100086222", "full",
             "2018年10月25日的点述文章以“人类的本质就是复读机”为题，正文还举论坛盖楼和《信任的进化》中复制上轮选择为例。",
             "采纳文章对游戏角色和网络接龙的并置，不把他所称游戏来路视为中文第一条可定位记录。",
             ["meaning","date"], "游戏归因与群聊归因分别据原各文；各自明确刊日不意味着有一条定论。"),
            ("mid-src-copy-bili-title-2018", "https://www.bilibili.com/video/BV1Jt41117Sp/", "metadata",
             "B站稿件索引标2018-11-18投稿，现题用“人类的本质是复读机”作创作者标题。",
             "可见的是题名和稿件时间，不能以此给题名写入定时，或当成画面里当事人的话。",
             ["platform_usage"], "现行索引保留完整词形，不采视频原声或用户发送记录。"),
            ("mid-src-copy-huxiu-2019", "https://www.huxiu.com/article/291792.html", "full",
             "2019年3月29日虎嗅文章将复读机与鸽子精、真香怪、柠檬精一并讨论，同时指出游戏中的复制选择与传播语境的复读含义不同。",
             "记录作者组织的并列表达和意义区别；其来路叙述不代替原帖，也不是年度流行语正式名次。",
             ["meaning"], "多词并列已见于2019年同期媒体，不用其说法替代其他词的起源。"),
            ("mid-src-copy-languageweekly-2019", "https://www.sohu.com/a/358750388_652594", "full",
             "语言文字周报账号标2019年12月6日发表的文章，以完整句形解释当年网络用语被模仿与转发的现象，并说“复读”是重复他人话语。",
             "采用该账号现文的用例及解释；文章标题是拿此句解读年度榜，不等于本句正式入选该榜。",
             ["meaning"], "话题文章的引述与是否列入年榜分别判断。"),
        )
        shared = (
            ("mid-src-acg19", ["meaning","platform_usage"], "标2020年1月10日站内作者正文有“复读机和鸽子”段，解释复述接龙；不采文中没有原帖支持的游戏首创归因。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2018年10月22日东北大学团委刊文已经写出“人类的本质是复读机”和“就是复读机”，用QQ群聊排队跟说举例；10月25日另一篇文章将此说法联系《信任的进化》。该游戏2017年7月标署的英文版文本可核Copycat角色，却没有提供中文整句的首发。标2018年11月的B站稿件现索引也显示完整词形；2019年文章将它与鸽子、真香等并列讨论。")
        self.assertEqual(self.entry["meaning"], "把重复别人发言、跟着接龙或照搬某种做法的人比作复读机。它既可以是顺着大家一起玩的自嘲，也可以讽刺没有独立判断的跟风。")
        self.assertEqual(self.entry["notes"], "2018年有带文章日期的两种完整汉语写法。游戏角色、群聊接龙和流行语首用是不同命题；B站索引的稿件日期不代表现题的写入时间。")
        self.assertEqual(self.entry["aliases"], ["复读机","复读","人类的本质就是复读机"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-human-copy", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-human-copy" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class HumanPigeonEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-human-pigeon")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-pigeon-moe-dict", "https://dict.revised.moe.edu.tw/dictView.jsp?ID=36626&la=0&powerMode=0", "full",
             "辞典“放鴿子”第3义为赴约上的爽约，与前两个实际放飞鸽子的义项分列。",
             "以辞书作普通说法的释义依据，不用词典的版本时间给网络短式、拟声词或最早来源定年。",
             ["meaning"], "爽约义是基于辞书的词义比较，不是完整网络构词过程。"),
            ("mid-src-pigeon-bili-dnf-2018", "https://www.bilibili.com/opus/132502395374417012", "full",
             "B站页面标2018年6月23日，作者现文在对每日更新频率的说明中，为“昨天鸽了”向读者道歉。",
             "只采作者更新说明内可见短句，不把标题中的周年日期当消息日期，也不使用所列作品的图片。",
             ["meaning","date","platform_usage"], "页面日期归本项公开材料；现文明确是作者自己未按节奏更新。"),
            ("mid-src-pigeon-bili-codol-2018", "https://www.bilibili.com/opus/188013464693703326", "full",
             "B站页面标2018年11月19日，作者在新篇开头写自己原计划较早更新，却“鸽了那么久”。",
             "采用正文的更新延期用法，不据日期判断短语第一次写下，也不把分析文章发布时间当相关游戏章节的更新日。",
             ["meaning","date","platform_usage"], "新篇已刊，作者用这个词指延期而不是作品永久取消。"),
            ("mid-src-pigeon-foreign-school-2019", "https://www.sohu.com/a/290230870_810288", "full",
             "标2019年1月19日的账号文章把“鸽子精”、复读机和真香怪等并列，还在相关段落开头用“鸽掉了”作玩笑。",
             "采用可复核的作者用词、并列和释义，不采文章列举的上海彩票、北京养鸽或鸽信等互未证实的词源说法。",
             ["meaning"], "同文既解释反复爽约者的称呼，也用‘鸽掉了’开篇打趣。"),
            ("mid-src-pigeon-nchu-2019", "https://www.sohu.com/a/316458669_657408", "full",
             "标2019年5月25日的青春昌航账号文章以“人类的本质是鸽子”说明“自鸽选手”，后者说的是不履行自己计划。",
             "只取同一篇对长句和向自己爽约的具体解释，不从文章的派生叙述推导词形发明或多种版本的先后。",
             ["meaning"], "原文以长句为底来解释延伸用法，相关词形与“鸽了”的短式分开。"),
            ("mid-src-pigeon-bili-soc-2019", "https://www.bilibili.com/opus/299231226214746004", "full",
             "B站页面标2019年9月15日，作者提到两个多月未见更新，以括号里面的“咕咕咕”打趣自己的更新间隔。",
             "此处拟声由具体上下文判归更新自嘲，不把所有鸽叫拟声或图表标题都当作同一个模因；不收录图表。",
             ["meaning","platform_usage"], "直接见拟声变体与发布间隔一道出现。"),
        )
        shared = (
            ("mid-src-acg19", ["meaning","platform_usage"], "标2020年1月10日的作者专栏把鸽子解释为爽约，所说辩论为网络笑话，不能定位现实辩论和首次使用。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "辞书把“放鸽子”的爽约义与真的放飞鸽子分开。标2018年6月、11月的B站专栏现文都用“鸽了”谈自己的更新延期。2019年1月文章将“鸽子精”与复读机、真香怪等并列，5月校园账号文章直接引“人类的本质是鸽子”；同年9月B站手机硬件专栏用“咕咕咕”调侃更新间隔。")
        self.assertEqual(self.entry["meaning"], "“鸽了”说自己或别人没按约赴约、交付或更新，既可能是暂时推迟，也可能是作罢。“鸽子精”是对经常爽约者的调侃，“咕咕咕”在延期语境里借鸽子叫声自嘲。")
        self.assertEqual(self.entry["notes"], "B站标于2018年的专栏现文提供更新延期用例。既有爽约义、更新说明、比喻性长句和拟声写法分别记录；网络短式的首创仍待定位。")
        self.assertEqual(self.entry["aliases"], ["鸽子精","咕咕咕","人类的本质是鸽子"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-human-pigeon", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-human-pigeon" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class ICanPreferenceEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-i-can")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-ican-moe-dict", "https://dict.revised.moe.edu.tw/dictView.jsp?ID=76228&la=0&powerMode=0", "full",
             "辞书把“可以”的“能够”义和“尚好”等义项分开；说明普通能力用法不等于网络里的偏好感叹。",
             "这里只用字典的传统义项作对照，不把辞书上的其他句式视为网络表达的最早记录。",
             ["meaning"], "普通句的能力义与资料所解释的评价用法各有来源。"),
            ("mid-src-ican-dcard-2019", "https://www.dcard.tw/f/tvepisode/p/231725723/b/7", "full",
             "原帖现题“這個我可以”，正文明确说喜欢相关演员；同页第7楼显示2019年7月23日并继续该欣赏话题。",
             "日期属于第7楼，短句来自原帖现题，不把它说成第7楼文字、精确写入时刻或当事人的现实同意。",
             ["meaning","date"], "引用话题作者公开文本的措辞，不附参与者个人资料、照片。"),
            ("mid-src-ican-thepaper-award-2019", "https://www.thepaper.cn/newsDetail_forward_5119368", "full",
             "澎湃2019年12月2日报道称《咬文嚼字》编辑部12月1日公布结果，并把“可/我可以”列为编辑解释的落选例。",
             "这里的落选只指该刊当届评选，不影响站内弹幕榜另行收录，不据此认定其他名单或词源。",
             ["meaning"], "区分同期同名文体的榜单，不把落选写成B站未收录。"),
            ("mid-src-ican-wenhui-award-2019", "https://wenhui.whb.cn/zhuzhan/xinwen/20191203/306612.html", "full",
             "文汇网2019年12月3日报道《语言文字周报》当年十大流行语，完整名单无“我可以”，采访段另提“可/我可以”在部分网民中流行。",
             "只记录当日公布名单和被报道的观察，不把未列榜写成所有评选落选，也不把年龄层观察写成使用限制。",
             ["meaning"], "被当年报道讨论不等于被周报列入评定名单。"),
            ("mid-src-ican-bili-mh-2019", "https://www.bilibili.com/video/BV1FJ411i79w/", "metadata",
             "站方索引显示标2019年12月5日的《怪物猎人》稿件，现简介用“我又可以了”“太可了”表示喜欢游戏造型。",
             "只采用索引所见简介与稿件日期，不从投稿日推定这些字句何时写入、片中言语或弹幕发送。",
             ["platform_usage"], "早期站方索引的游戏审美语境，不属于表达能力或许可。"),
            ("mid-src-ican-bili-fandom-emphasis", "https://www.bilibili.com/video/BV1YJ411L749/", "metadata",
             "B站稿件索引现题在语音抽卡话题中另写完整的加强式“我太可以了”。",
             "只记录索引现题中的加强式，不据此核对原视频、标题创作时间或原有声素材。",
             ["platform_usage"], "区别直接可见的标题用词与具体视频的台词传播。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "IT之家同期报道所列年度弹幕热词包括“我可以”；榜首及有明确次数的是AWSL，不是本词。"),
            ("mid-src-2019-danmu-ruye", ["meaning"], "该篇二手解说提供欣赏用法和自拟例子；不采其中艺人首创解释，不看作站方原始弹幕。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "Dcard一则影视讨论的现题用“這個我可以”表达对演员的欣赏，所连原回复页标2019年7月23日。2019年12月4日的报道记录“我可以”入选B站年度弹幕；同期两份语言文字榜的正式名单都没有收录此式。B站现存稿件索引也保留在游戏造型、语音活动等语境中用“我太可以了”或“太可了”的写法。")
        self.assertEqual(self.entry["meaning"], "在欣赏人物、角色、作品或设计时，用“我可以”表示喜欢、认可或愿意接受；“我太可以了”加强这种语气。普通叙述中的“我可以”也可能只是在说明自己有能力。")
        self.assertEqual(self.entry["notes"], "影视讨论页的第7楼日期属于该回复，短句见于主帖现题。两种语言文字榜、B站年度弹幕名单和站内稿件的现题或现简介分别记录。欣赏式的感叹不同于实际能力或承诺；早期站内全文用例与首用仍待定位。")
        self.assertEqual(self.entry["aliases"], ["我太可以了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-i-can", "partial", ["origin","platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-i-can" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class LandlordSonEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-landlord-son")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-landlord-ifeng-sport-2016", "https://isports.ifeng.com/c/7fHBBd1GgKR", "full",
             "凤凰网2016年8月28日所载《京华时报》采访，把“地主家的傻儿子”列为网友称呼马龙的爱称之一，并记录马龙说比较喜欢这一称呼。",
             "日期是所载报道的页面日期；采用运动员公开采访中对昵称的回应，不推断身份、身体或智力，也不把昵称归为本人创造。",
             ["meaning","date"], "受访者回应的是已在球迷使用的一个昵称。"),
            ("mid-src-landlord-sohu-sport-2016", "https://news.sohu.com/20160929/n469370356.shtml", "full",
             "搜狐2016年9月29日所载《新文化报》新闻，标题用复数式“地主家的傻儿子们”，正文说明是网友对国乒队员的昵称。",
             "只采用刊页、所记球迷用语与标题复数形式；不认作选手实名、家世或行为评定，也不凭一篇报道断来路。",
             ["meaning","date"], "复数写法说明语境不只指一个人。"),
            ("mid-src-landlord-sina-show-2016", "https://ent.sina.com.cn/z/v/2016-12-21/doc-ifxytqaw0199066.shtml", "full",
             "新浪娱乐标2016年12月21日的综艺报道，标题用省略‘的’的短写，正文以完整‘地主家的傻儿子’形容节目里的小太阳造型。",
             "比喻是这篇报道对造型的用词，不采原视频、嘉宾对白或实际人格判断。",
             ["meaning","date"], "娱闻文字把公开节目形象与游戏、国乒称呼区分开。"),
            ("mid-src-landlord-bili-game-meta", "https://www.bilibili.com/video/BV1AW41187BH/", "metadata",
             "站方索引所见稿件标2017年12月18日，分集内容名中显示“〖地主家的傻儿子〗勇者斗恶龙7（3ds）娱乐实况解说第十三期”。",
             "只采用索引所见分集标题和整体稿件时间，不给第十三期独立定日，也不据此认定游戏对白或弹幕。",
             ["platform_usage"], "分集现名和整体稿件日各属于不同元数据层。"),
            ("mid-src-landlord-bili-game-text-2019", "https://www.bilibili.com/opus/214125104921889597", "full",
             "B站页面标2019年1月29日，游戏评论的现行正文用“地主家的傻儿子”调侃游戏故事中的虚构人物。",
             "采用作者自行叙述的比喻，不将它归为游戏原对白，也不据虚构人物绰号判定现实人物。",
             ["meaning","platform_usage"], "站内当代作者直接用词，与现实球迷用法和公布结果分别保留。"),
        )
        shared = (
            ("mid-src-annual17", ["date"], "2017年12月20日所载结果将本词列为紧随年度弹幕“囍”的热词之一，给出次数的是“囍”。"),
            ("mid-src-2017-danmu-yys", ["meaning"], "2018年1月2日新浪所载游研社回顾称本词第三，解释为蠢萌表现，而非判定现实身份或智力。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "凤凰网2016年8月28日所载《京华时报》采访记录了球迷用它称呼马龙、运动员回应这一昵称；9月29日《新文化报》转载稿出现称呼国乒队员的复数式，12月21日新浪娱乐另用它形容节目造型。2017年12月20日公布的B站年度热词已有此项，游研社随后回顾称其排第三。2019年B站游戏评论的现文也用它调侃虚构角色。")
        self.assertEqual(self.entry["meaning"], "借“地主家的傻儿子”调侃人物憨直、逗趣或看起来有些笨拙，也可以带亲昵语气。它在这些场合是比喻或昵称，实际指向由具体语境决定。")
        self.assertEqual(self.entry["notes"], "2016年报道记录球迷称呼和节目造型等用例。现实球迷称呼与虚构角色的调侃各有语境，年度名次不确定任何一处为短语首用。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-landlord-son", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-landlord-son" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class MainStartEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-main-start")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-main-start-table-tennis-2016", "https://www.bilibili.com/video/BV1Cs411z7F3/", "metadata",
             "公开索引将稿件投稿标为2016年4月16日11:53:04，简介含“1分41秒正片开始”。",
             "仅采用索引所见稿件日期与简介元数据；1分41秒是简介给出的播放位置，不是投稿、简介写入或弹幕发送时间。",
             ["meaning"], "视频简介用该句提示进入正式内容，标示的是播放位置。"),
            ("mid-src-main-start-yuying-2019", "https://tech.sina.com.cn/csj/2019-12-05/doc-iihnzhfz3737241.shtml", "full",
             "2019年12月5日的文章记有一位视频作者发现粉丝在他读音出错时，借“正片开始”来调侃。同文另举吃播、美妆和游戏的反差场景，说明观众用“注入灵魂”评价突出细节的语境。",
             "“正片开始”：仅采用文章所记的一种戏谑场景；未定位对应视频、弹幕记录或发送时间。“注入灵魂”：采用文章作者的举例，不当作可定位的原始弹幕、发送时间或单项次数。",
             ["meaning"], "作者收到与读音相关的戏谑反馈是文章所述个案，不是字面上的正式段落开始。"),
            ("mid-src-main-start-bili-gallery-2023", "https://www.bilibili.com/opus/752119554821324822", "full",
             "B站音游图集页面标2023年1月17日；作者在正文开场说明后使用“正片开始”作小标题。",
             "只采用可读的章节标题、前后文字和页面日期；标题是作者写的章节引导，不是观众弹幕或所链接视频的原话。",
             ["platform_usage","meaning"], "B站作者在图集正文的开场说明后用该词引入正篇。"),
            ("mid-src-main-start-wang-register-2023", "https://pdf.hanspub.org/ML20231100000_92958978.pdf#page=5", "full",
             "王章华2023年研究在PDF第5页（印刷5526页）讨论图5(a)中的电竞弹幕，把“正片开始”列为营造气氛的用例；图位于PDF第6页（印刷5527页）。",
             "采用作者的语境分析；相关图表未标明能够定位该词的原稿件或原弹幕发送时间。",
             ["meaning"], "电竞比赛样例中，该词的功能是烘托观看气氛，不能以论文刊年代替弹幕发送时间。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "2019年12月4日的结果报道列出本词，不提供该词单项发送量或首见时间。"),
            ("mid-src-2019-danmu-lens", ["meaning"], "正文将该句解释为提示值得看的段落，并写到烘托气氛和制造期待。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "B站一份标示2016年4月16日投稿的乒乓球视频索引在简介中显示用该句提示进入正片，稿件日期与简介文字写入时间分开。2019年12月4日的年度弹幕报道列出该词；12月5日，Lens解释观众借它提示值得看的内容，《娱乐硬糖》的采访报道另记粉丝用它调侃创作者的读音。B站页面标2023年1月17日的音游图集在正文以该句作小标题；同年王章华把电竞弹幕表中的该句当作烘托气氛的例子。")
        self.assertEqual(self.entry["meaning"], "字面上提示正式内容开始；用作弹幕时也可提醒期待的段落将至、烘托气氛，或把一个意外细节开玩笑地当作整段的重点。")
        self.assertEqual(self.entry["notes"], "稿件简介和专栏章节标题是作者提示，榜单记录年度传播，采访与论文分别记录观众戏用和弹幕语境。网络转用的最初时间与对应原始弹幕条目仍待考。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-main-start", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-main-start" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class NiceSmellQuestionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-nice-smell-question")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-nice-smell-bili-idioms-2019", "https://www.bilibili.com/video/av67773747/", "metadata",
             "投稿页标2019年9月14日23:32:56；现选集第2项标题为“这么快的成语记忆方法，它不香吗？”。",
             "只采整体稿件投稿日期和当前分集题名；分集标题并非整个稿件标题或简介，整体投稿日不确定分集加入或题名写入时间。",
             ["meaning"], "分集题名用该反问介绍一个值得选的记忆方法。"),
            ("mid-src-nice-smell-taptap-guide-2019", "https://www.taptap.cn/moment/15221263681193711", "full",
             "2019年12月1日标日的攻略现正文在讨论角色解锁时用“抽卡它不香吗？”，用作两种游戏内选择的比较。",
             "只采正文反问及页上日期；正文用例不构成对游戏内消费的建议，也不提供措辞最初写入时间。",
             ["date","meaning"], "论坛攻略正文使用完整句式，页面日期记该贴。"),
            ("mid-src-nice-smell-roadstore-2020", "https://www.huxiu.com/article/362104.html", "full",
             "虎嗅2020年6月10日刊载的署名评论使用手机选择举例，并区分自嘲与强势推荐，也转述一条短视频口语形式。",
             "标题是作者的评价，不是评奖结果；转述的短视频用语不能确定该句由谁首创、何时首次发布。",
             ["meaning"], "两种语气及短视频传播例是评论作者的归纳与转述。"),
            ("mid-src-nice-smell-bili-shoes-2021", "https://www.bilibili.com/opus/498628785196693949", "full",
             "页面标2021年3月5日；B站作者在正文比较几款球鞋后，用“它不香吗”反问为何不选其他价格较低的鞋。",
             "仅以现正文为B站作者使用完整句式的例子；它不是该句式的原始弹幕、初出证明或商品推荐。",
             ["platform_usage","meaning"], "完整词形在站内作者文章的价格比较段落可见。"),
            ("mid-src-nice-smell-clsw-2023", "https://www.colips.org/conferences/clsw2023/proceedings/papers/138.pdf#page=1", "full",
             "王婷婷、曾立英2023年论文第1页前言以“XX 它不香吗”为例，把它和“真香定律”联系起来，解释为引导比较的反问。",
             "这是论文前言给出的释源说法；该段没有提供形成过程、首发记录或可定位到具体视频的历史材料。",
             ["meaning"], "释源是论文作者的理解，不是由已定位原帖串起的传播链。"),
        )
        shared = (
            ("mid-src-words20", ["meaning"], "2020年12月16日评选报道在入选词“你品，你细品”的释义后列出“××它不香吗？”作为相近反问；它并不在这份十项名单中。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "B站标示2019年9月14日投稿的成语课程里，现有第二分集标题借该句推荐记忆方法；12月1日标日的TapTap攻略现正文用它比较两种游戏内选择。2020年6月，公路商店列举自嘲和强势推荐等用法，并举短视频口语例；同年12月《语言文字周报》把它作为相近反问举例，不是该榜单的入选条目。B站2021年3月标日的球鞋测评正文用它推荐替代选择；2023年王婷婷、曾立英的论文前言把这一句式与“真香”联系起来。")
        self.assertEqual(self.entry["meaning"], "用“某个选择＋它不香吗”或“某个选择＋不香吗”的反问，突出自己更看好的做法；可用来推荐、比较或自嘲，语气强时也会让人觉得在替对方做决定。")
        self.assertEqual(self.entry["notes"], "这句强调一项选择的吸引力，“真香”常写先拒绝、后转为认同，两者分列。短视频口语例和论文前言提供两种传播解释，早期句式仍以可核文字用例为据。")
        self.assertEqual(self.entry["aliases"], ["不香吗"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-nice-smell-question", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-nice-smell-question" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class NoWayEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-no-way")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-no-way-taptap-progress-2020", "https://www.taptap.cn/moment/30695071003183040", "full",
             "2020年7月10日标日的《冒险与挖矿》进度帖正文在说游戏预约时连用三次“不会吧”，随后问“不会真有人还没预约吧”。",
             "采用贴文的反问用法和页面标日；其语境是打趣预约，所预告的时间是宣布回归公测上线时间的日期，不是上线日或句子的初出日期。",
             ["meaning","date"], "游戏团队的公开进度帖现正文在游戏预约处使用三连问。"),
            ("mid-src-no-way-tiaohai-2020", "https://k.sina.cn/article_1841881793_v6dc8e2c101900pcte.html", "full",
             "2020年7月25日所载文章在标题用无逗号双连式，正文比较挖苦和自嘲，也将口头语的来历归于游戏主播。",
             "只采句式、例示和归属为评论作者的说法；标题是文章评价，并没有公布评选，文中没有可据以核定首次说出时间的直播原件。",
             ["meaning"], "转载页标日和评论者举例与直播原录分开。"),
            ("mid-src-no-way-bili-drawing-2020", "https://www.bilibili.com/video/BV1Tf4y197cv/", "metadata",
             "投稿页标2020年8月9日10:08:03；当前绘画视频简介用“不会吧不会吧，不会真的有人看简介吧”与读者开玩笑。",
             "只采稿件页投稿日及当前简介；不把它写成标题、视频台词或弹幕，也不据投稿日推定简介措辞的写入时间。",
             ["meaning"], "作者简介的玩笑指向读简介这件事。"),
            ("mid-src-no-way-banyuetan-2020", "https://news.sina.cn/2020-11-03/detail-iiznctkc9208067.d.html", "full",
             "新浪页面标2020年11月3日，注明来源《半月谈》2020年第20期；文章标题使用完整反问，正文把“不会吧”列为夸张设问的例子。",
             "11月3日是转载页面所标日期；文中谈网络直播对一类反讽话语的助推，未指称本句首发人、首发期或B站传入路径。",
             ["meaning"], "报道关注反讽语境，不是具体主播原言。"),
            ("mid-src-no-way-bili-cards-2022", "https://www.bilibili.com/opus/741687328338083844", "full",
             "B站卡牌游戏专栏页面标2022年12月20日；作者在单卡评价中先写“不会真的有人”反问，再接“不会吧不会吧”。",
             "只采用作者关于游戏卡牌的现正文句式；不据此断定首次使用日期、此前各写法的先后或其他传播平台。",
             ["platform_usage","meaning"], "站内现正文是先加具体反问、再双连的倒序例。"),
        )
        shared = (
            ("mid-src-game20", ["meaning"], "17173的2020年游戏流行语专题列出连问，并归为一位游戏主播的常用句式；未列录播原件或首次使用时间。"),
            ("mid-src-words20", ["meaning"], "2020年12月16日评选报道在入选词“你品，你细品”条目下用“不会吧，不会吧，不会真的有人××？”举相近句式，十项正式名单没有本词。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2020年7月10日标日的TapTap《冒险与挖矿》进度帖现正文以三连问打趣预约情况；7月25日新浪转载的跳海大院文章讨论双连式、自嘲和挖苦。B站8月9日标日的绘画稿现简介以双连式调侃有人看简介。11月3日新浪刊载的《半月谈》用整组反问作标题；12月17173把这一句式联系到游戏直播，《语言文字周报》把它作为相近反问举例而非入选流行语。B站2022年12月一篇卡牌游戏专栏现正文也有先问“不会真的有人”、再连说“不会吧”的倒序写法。")
        self.assertEqual(self.entry["meaning"], "连说“不会吧”，常接或回接“不会真有人……吧”，把惊讶说得夸张；可拿自己或场面开玩笑，也可用反问讥讽别人的做法。")
        self.assertEqual(self.entry["notes"], "双连、三连与只保留后半问句的写法均有文字用例，反讽与自嘲依语境区分。两篇媒体对直播口头语的转述缺少可以核对的首发直播时间和原录。")
        self.assertEqual(self.entry["aliases"], ["不会真有人","不会真的有人","不会吧不会吧"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-no-way", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-no-way" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class OddKnowledgeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-odd-knowledge")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-odd-knowledge-bili-caption-2020", "https://www.bilibili.com/opus/366846234927636705", "full",
             "平台页面标2020年3月15日；图集现题把完整词形和“mur猫表情包”并列，作者开头也用完整词形向读者介绍图集。",
             "只采用当前题名、作者开头文字和页面日期；不将汇集者当作图像或中文配文作者，不以该页确定图像上游或首发。",
             ["date","platform_usage","meaning"], "可直读作者现正文开头的完整词形，证实一处猫表情配文语境。"),
            ("mid-src-odd-knowledge-dt-2020", "https://tech.sina.com.cn/csj/2020-04-16/doc-iircuyvh8046538.shtml", "full",
             "2020年4月16日，DT财经在介绍B站学习视频的正文中直接使用完整词形，解释它可以表达看过科普后发现还有很多事情不了解。",
             "正文用语与文章研究的视频样本是两类材料；视频采样量不是这句话出现的次数或弹幕来源。",
             ["date","meaning"], "媒体把原句用在讨论知识视频的语境中。"),
            ("mid-src-odd-knowledge-bhu-2020", "https://m.thepaper.cn/newsDetail_forward_6999958", "full",
             "2020年4月16日刊发的文章记载知乎当年愚人节测试B乎，并把“奇怪的知识增加了”列为其中一个栏目名。",
             "采用报道中的页面观察；它不是B站栏目的名称，也不等于保存了当时的知乎原界面或确认长期上线。",
             ["date","meaning"], "引作外部平台试验栏目名称的媒体报道。"),
            ("mid-src-odd-knowledge-ecnu-2020", "https://sghexport.shobserver.com/html/toutiao/2020/09/22/266963.html", "full",
             "2020年9月22日刊载的正文问答里，徐默凡把“奇怪的知识增加了”举为自己对2020年上半年印象深刻的流行语之一。",
             "仅作为受访者当年举例；与同文介绍的《前排吃瓜——流行语百词榜》收录和语言年度评选相区分。",
             ["date"], "访谈中的个人年度观察，不是公布榜单或书目收录依据。"),
            ("mid-src-odd-knowledge-bili-fandom-2024", "https://www.bilibili.com/opus/789121922163015716", "full",
             "B站专栏标编辑于2024年12月3日；在介绍一组同人称呼后，作者以“所以说，奇怪的知识又增加了”收束正文。",
             "只采用作者现正文的收束句；日期是页面编辑时间，不据文中外链、截图推定该句或配图的来源。",
             ["platform_usage","meaning"], "当作了解偏门知识后的感叹，使用带“又”的句式。"),
        )
        shared = (
            ("mid-src-knowledge-bili", ["meaning"], "既有题名索引同时标出猫表情和“又双叒叕”变体；投稿日不等于题名文字写入时间。"),
            ("mid-src-knowledge", ["meaning"], "专栏检索摘要描述配文和鬼畜使用；未取得支持图像谱系或词语首见的原件。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "既有索引把一份含“又双叒叕”变体的猫表情视频标为2020年2月19日投稿。3月15日标日的B站图集现题和作者正文开头均有本词，记录了配图语境。4月16日DT财经在B站学习内容报道中直接使用这句话，同日消费最前线另记知乎测试的B乎把它用作栏目名；9月22日刊载的访谈中，徐默凡把它列作自己对当年上半年印象深的流行语。B站2024年12月3日标为编辑的一篇同人称呼介绍，现正文以“奇怪的知识又增加了”收束。")
        self.assertEqual(self.entry["meaning"], "发现意外、冷门或看似没什么用的信息时，用这句话打趣自己又多懂了一点；它也可作介绍冷知识的标题，并不特指某张配图。")
        self.assertEqual(self.entry["notes"], "2020年材料分别记录图集配文、科普写法及栏目名，较晚的站内专栏用作收束。中文配文首用、最早的图文搭配和上游图像来历是不同问题。")
        self.assertEqual(self.entry["aliases"], ["知识增加","奇怪的知识又增加了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-odd-knowledge", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-odd-knowledge" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [] )

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class PeachEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-peach")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-peach-bili-av-2019", "https://www.bilibili.com/video/av53053244/", "metadata",
             "B站稿件页标2019年5月20日投稿，现题为“你在想peach”。",
             "只采用当前标题和页面的投稿日；标题中的混写与播放内容、弹幕和标题最初写入时间区分。",
             ["meaning"], "2019年标日的稿件，现题直接可见英文混写。"),
            ("mid-src-peach-mnw-2019", "https://www.mnw.cn/keji/internet/2176381.html", "full",
             "2019年7月5日闽南网转载的正文分别解释 peach 的汉语义“桃子”、和“屁吃”的近音及用来打趣白日梦的意思，并转述主播有此中文口头语。",
             "转载页的日期不是口头语首次说出的日期；没有提供可定位的直播原件或首创证据。",
             ["date","meaning"], "正文确认三种形式间的近音与词义关系；主播归因保留为转述。"),
            ("mid-src-peach-bili-fiction-setting-2019", "https://www.bilibili.com/opus/307392527364478275", "full",
             "页面标2019年10月7日；游戏设定介绍在第一处配图下有“一名赎罪修女（你在想桃子）”文字，使用完整中文形式作括号调侃。",
             "只采用作者现有图注和页面日期；不把文字当作游戏原台词、弹幕或图像作者的说明。",
             ["date","platform_usage","meaning"], "作者文章中的当前图注直接用有“桃子”的中文形式。"),
            ("mid-src-peach-bili-vtuber-gloss-2020", "https://www.bilibili.com/opus/351372038996784671", "full",
             "B站标2020年2月2日的粉丝问答正文在“桃子”条下并列“你在想屁吃”“你在想peach”和“你在想桃子”。",
             "这是现有的粉丝用语解释；词形依次列出不等于证明形成顺序、最早写者或已定位的直播弹幕。",
             ["meaning"], "站内问答说明粉丝语境中的“桃子”可作为该句简称。"),
        )
        shared = (
            ("mid-src-memes19", ["date","meaning"], "新浪看点页面标2020年1月11日，正文报道1月9日的2019年度流行梗公布并列出本词；该活动与2019年12月4日的年度弹幕区分。"),
            ("mid-src-acg19", ["meaning"], "B站作者在2020年1月10日标日的文章现文回顾网友以中文、英文混写和谐音三种形式留言，未定位那些留言原帖和时间。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "B站标为2019年5月20日投稿的稿件现题是“你在想peach”。7月5日闽南网转载的释义已并列解释英文混写、中文谐音和“桃子”，并转述游戏直播的口头语说法。10月7日标日的B站游戏设定专栏现图注用“你在想桃子”作括号调侃。2020年1月社区盘点记载该词入围B站2019年度流行梗大赏，与2019年12月公布的年度弹幕是两份盘点。同月B站作者回顾其收到的三种写法留言，2月的站内粉丝问答也把这三种词形并列解释。")
        self.assertEqual(self.entry["meaning"], "把“想屁吃”用近音英语 peach 改写，再把 peach 写成汉语词义“桃子”，借此打趣愿望不切实际；也可用于自嘲。")
        self.assertEqual(self.entry["notes"], "近音关系发生在 peach 和“屁吃”之间，“桃子”是词义替换。可见文字用例与媒体转述分列；主播口头语、最早的英语混写与首次改写成“桃子”的时间不能互代。")
        self.assertEqual(self.entry["aliases"], ["你在想peach","想屁吃"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-peach", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-peach" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class RealDanmakuEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-real")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-real-moe-dict", "https://dict.revised.moe.edu.tw/dictView.jsp?ID=116479", "full",
             "“真實”条释为真确实在而不虚假，并引用古文和小说例句。",
             "仅支持普通词义；古籍例证不能确定作为弹幕、反讽用语或其变体的出现时间。",
             ["meaning"], "可核普通义，区别于网络上用它表示被内容戳中。"),
            ("mid-src-real-bangumi-review-2018", "https://bangumi.tv/blog/283152", "full",
             "2018年10月28日标日的动画影评现题为“过于真实，引起不适”，正文照用该句并谈虚构情节怎样让观众想到自己的青春经历。",
             "仅采用作者影评题名、正文用语与页面日期；它不是片中台词、原始弹幕或该句首见。",
             ["date","meaning"], "年度发布前标日的站外影评用该变体评价过于贴近生活的虚构情节。"),
            ("mid-src-real-gamersky-release-2018", "https://www.gamersky.com/news/201812/1138535.shtml", "full",
             "2018年12月27日游民星空页面署来源为哔哩哔哩，正文记“真实”获当年年度弹幕，出现477065次。",
             "只采公布材料口径：该数字是所标年度弹幕发送次数，不是用户数或各变体各自次数；网页未提供历史弹幕逐条记录。",
             ["date"], "署名站方的刊载记录年度结果与次数，两个变体另由影评和B站作者现文举证。"),
            ("mid-src-real-bili-badge-2020", "https://www.bilibili.com/opus/414768019728788789", "full",
             "B站专栏页面标2020年7月22日；作者介绍直播间粉丝勋章显示变化，在现正文括号中以“太真实了”自嘲。",
             "只采作者现有正文和页面日期；作者使用实例不等于观众弹幕或对当时平台规则的独立确认。",
             ["platform_usage","meaning"], "直接站内用例是作者自己的括号感叹，不借统计推论单独弹幕时点。"),
        )
        shared = (
            ("mid-src-annual18", ["date","meaning"], "IT之家2018年12月27日报道中的年度名单和委员会释义，支持年度流行及共鸣义，不是逐条弹幕原件。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2018年10月28日标日的Bangumi影评以“过于真实，引起不适”作题，正文把虚构动画的情节和青春经历联系起来。12月27日发布的2018年B站年度弹幕中，“真实”居首，署名为哔哩哔哩的发布材料给出477065次。B站2020年7月22日标日的作者专栏现正文在谈直播间粉丝勋章改版时用“太真实了”自嘲。")
        self.assertEqual(self.entry["meaning"], "普通词义指实在、不虚假。弹幕和评论中的“真实”“太真实了”“过于真实”可表示情节或言论让人想起自身经历，连虚构场面也能引发共鸣；带上“引起不适”等话时也常用来调侃。")
        self.assertEqual(self.entry["notes"], "辞典的普通义与弹幕中的共鸣义分开。477065记录年度活动报告的弹幕次数，不是独立用户数，也没有公布两种变体各自的计数；榜单日期不作最初用法的时间。")
        self.assertEqual(self.entry["aliases"], ["过于真实","太真实了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-real", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-real" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class SourEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-sour")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-sour-tsinghua-2019", "https://qxcm.tsjc.tsinghua.edu.cn/folder150/folder151/folder153/folder571/2019-03-13/1234.html", "full",
             "页面标2019年3月；标题和正文直接使用“我酸了”，正文区分自嘲、艳羡与轻微嫉妒。",
             "只据页面所标月份记文章年代；文中把2019年2月14日情境的对话作归纳，不替代原帖或原评论时间；电竞圈起因也是文中说法。",
             ["date","meaning"], "当月校媒正文已有准确词形和多种情绪的用法解释。"),
            ("mid-src-sour-bili-cytus-2019", "https://www.bilibili.com/opus/239993272034252086", "full",
             "B站页面标2019年4月8日；作者在音游情感情节整理后用括号“我酸了”写自己的反应。",
             "只采作者现正文与页面日期；括号是作者的插话而非游戏台词、弹幕或虚构时间线中的事件用语。",
             ["platform_usage","date","meaning"], "站内作者用短语对故事里的人物关系表达羡慕式感叹。"),
            ("mid-src-sour-taptap-player-2019", "https://www.taptap.cn/moment/15230240548716971?group_id=127230", "full",
             "TapTap页面标2019年11月2日，帖子题名“我酸了”，正文抱怨无法证明自己是测试玩家。",
             "只采用帖子题目、正文语境及页面所标日期，无需依据印象推断作者真实情绪或核实活动规则。",
             ["date","meaning"], "站外发帖者用这个标题表达对无法证明自己是测试玩家的郁闷。"),
            ("mid-src-sour-yw-coverage-2019", "https://www.thecover.cn/news/3114241", "full",
             "《封面新闻》所载《咬文嚼字》2019年度十大流行语名单列“柠檬精”，该项释义另列“我柠檬了”和“我酸了”作为相关说法。",
             "证明这一名单实际收录的词形和释义词形的区别；不将释义中的变体另列为正式入选项。",
             ["meaning"], "《咬文嚼字》选的是“柠檬精”，“我酸了”作为相关说法出现在解说里。"),
            ("mid-src-sour-yyz-weekly-2019", "https://www.sohu.com/a/358158620_550962", "full",
             "2019年12月3日报道《语言文字周报》正式发布十大网络流行语，其中单列“我酸了”；释义用“我柠檬了”举变体。",
             "记录的是这一报刊榜单的收录和释义；和《咬文嚼字》、汉语盘点和翻译热词名单分开，不将它作起源证明。",
             ["date","meaning"], "正式名单用完整第一人称句式；释义把它和“我柠檬了”并列讨论。"),
            ("mid-src-sour-cp-translation-2019", "https://www.cp.com.cn/Content/2020/01-07/0952050870.html", "full",
             "商务印书馆2020年1月7日发布页的2019年度十大翻译热词以“柠檬精（我酸了）”列为同一项。",
             "这是该翻译热词榜用一个条目并列写法，不等于汉语盘点收录了同一写法，也不证明三个词形的历史先后。",
             ["date","meaning"], "翻译榜把两种形式合为一项，与《语言文字周报》单列“我酸了”不同。"),
        )
        shared = (
            ("mid-src-acg19", ["meaning"], "2020年1月10日标日的社区专栏回顾2019年用法，以“酸了”“我好酸啊”举羡慕、嫉妒和吃醋三种语境；不是原评论的发送记录。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "清华大学新闻与传播学院《清新时报》2019年3月页面的标题和正文已用“我酸了”说明羡慕、自嘲与轻微嫉妒。4月8日标日的B站音游剧情整理现正文在感情情节后以它作作者旁白；11月2日标日的TapTap帖子也直接用作标题。《封面新闻》报道所列《咬文嚼字》2019年度榜的入选词是“柠檬精”，12月3日《语言文字周报》发布的十大网络流行语则单列“我酸了”。2020年1月7日商务印书馆页面的翻译热词榜把它放在“柠檬精”后的括号里，B站1月10日标日的社区盘点则解释了几种不同的情绪。")
        self.assertEqual(self.entry["meaning"], "用味觉的“酸”打趣自己看到别人得到好东西时的羡慕，也可能带轻微嫉妒。“我柠檬了”是同类说法，“柠檬精”则称呼表现出这种情绪的人。")
        self.assertEqual(self.entry["notes"], "两种年度流行语名单和一份翻译热词表的收录写法各不相同。游戏剧情整理中的用语是作者反应，纸媒、校园文章和榜单释义提供传播记录。")
        self.assertEqual(self.entry["aliases"], ["柠檬精","酸了","我柠檬了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-sour", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-sour" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class StandardEndingEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-standard-ending")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-standard-ending-danmaku-sample-2017", "https://github.com/open-android/DanmakuFlame/blob/e6743a749af52a1e8eeed6b5e6ca4acc055f9a00/README.md#L85", "full",
             "2017年1月17日版README第85行的XML示例文字为“标准结局”；样例时间字段按UTC+8换算的日期为2015年1月26日。",
             "2015年1月26日是样例所载字段换算，不是已核实的原弹幕发送日期；此处不据样例确定原节目。",
             ["date","meaning"], "2017年是所链接README版本的日期，2015年是样例字段换算的日期。"),
            ("mid-src-standard-ending-bili-zhonghua-2019", "https://www.bilibili.com/opus/218196098260030426", "full",
             "B站动画专栏页面标2019年2月8日；作者在第一节第2项的现正文里用“标准结局”形容观众预期的反派被击败，与《中华小子》实际收尾相对照。",
             "只采用专栏作者现有文字和页面所示日期；不是动画台词、播出时间、制作方对结尾的定义或观众弹幕。",
             ["platform_usage","date","meaning"], "2019年站内作者讨论动画结尾时直接把“标准结局”用于有惯例的收尾。"),
            ("mid-src-standard-ending-bili-jojo-index-2018", "https://www.bilibili.com/video/BV1qW411P78S/", "metadata",
             "公开索引将B站合集页面标为2018年5月30日投稿；索引所见标题并列“未完待续”“标准结局”和“To Be Continued”。",
             "只采索引所见投稿时间与题名；不能把投稿时间作题名写入时间，也未依据索引核定画面、音乐或初次剪辑发布。",
             ["meaning"], "二创合集在题名中并列称呼，是文字标签而非动画原文。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "2019年12月4日的年度结果报道列出“标准结局”，不支持该词单项发送量或其最早时间。"),
            ("mid-src-2019-danmu-ruye", ["meaning"], "社区文章按符合剧情走向和观众预期解释该词；释义和年榜非可定位的弹幕原件。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "DanmakuFlame项目2017年1月17日版说明文的XML示例保存了完整“标准结局”，其中一条的日期字段换算为2015年1月26日（UTC+8）。一份标为2018年5月30日投稿的B站JOJO二创合集索引把它和“未完待续／To Be Continued”并列在题名。2019年2月8日标日的B站《中华小子》评论现正文则用“标准结局”和该剧不按套路的结尾作对照。2019年12月4日年度弹幕报道列出该词；同月的社区文章解释它如何指向符合剧情或观众预期的结尾。")
        self.assertEqual(self.entry["meaning"], "看到符合熟悉套路或自己预期的收尾时，用“标准结局”作评论；在一些动画二创的题名里，它也和“未完待续／To Be Continued”等并列，用来标记一种剪辑收尾方式。")
        self.assertEqual(self.entry["notes"], "2017年说明文中的样本和当年平台原弹幕分开；2015年是样例所记时间值，未以原弹幕核定。聊天语境和二创剪辑的称呼分别可见，不据题名确定单一来源或首次使用时间。")
        sample = self.sources["mid-src-standard-ending-danmaku-sample-2017"]["supports"]
        self.assertNotRegex(sample, r"(?<![0-9])[0-9]{7,}(?![0-9])")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-standard-ending", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-standard-ending" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class DanmakuPhotoEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-take-photo")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-take-photo-moe-dict", "https://dict.revised.moe.edu.tw/dictView.jsp?ID=79526&la=0&powerMode=0", "full",
             "“合影”条分列一起照相和一起拍下的照片两义。",
             "只支持现实拍照的词义；不为网络弹幕义提供日期或来源。",
             ["meaning"], "普通词既是动作也可指照片，与弹幕中的比喻用法分开。"),
            ("mid-src-take-photo-sina-ipo-2018", "https://tech.sina.cn/i/gn/2018-03-29/detail-ifysqfni2090726.d.html?wm=3049_0015", "full",
             "2018年3月29日新浪科技报道写，陈睿前一日在B站上传的上市宣传视频里出现“合影留念”弹幕；接着另提上市直播也有许多弹幕。",
             "“合影留念”文本是报道对宣传视频的记载，不据此确认直播间同词、逐条发送时间、弹幕数量或本词首用。",
             ["meaning","date"], "同期报道把“合影留念”放在B站上市宣传视频的观众打卡情境中。"),
        )
        shared = (
            ("mid-src-annual18", ["date"], "2018年12月27日的年榜报道列出本词；不是原弹幕的发送记录。"),
            ("mid-src-2018-danmu-ifanr", ["date","meaning"], "报道列本词为2018十大弹幕中的第五项，另以经典桥段和视频片尾说明发“合影留念”的用途；报道未给该词单项发送量。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "新浪科技2018年3月29日的报道记载，前一天B站上市宣传视频里出现“合影留念”弹幕。12月27日年度弹幕结果把“合影”列在第五项；爱范儿同日报道用经典桥段和视频片尾解释这种文字打卡，与现实合照不同。")
        self.assertEqual(self.entry["meaning"], "普通词义是一起拍照或共同拍下的照片。视频里发“合影”或“合影留念”，是借拍照来比喻用弹幕在值得记住的场面留下看过的记号。")
        self.assertEqual(self.entry["notes"], "年度榜记当年入选，报道记观看场景，辞典区分拍照动作和照片。弹幕“合影”不用真的同框；可定位的站内原文或弹幕条目和短语首用仍待补证。")
        self.assertEqual(self.entry["aliases"], ["合影留念"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-take-photo", "partial", ["origin","platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-take-photo" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class TasteTwiceEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-taste")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-taste-digitaling-2019", "https://www.digitaling.com/articles/241611.html", "full",
             "数英页面标2019年12月14日，作者在第06项给出“你品，你细品”，解释作提示隐含意思，并转述买包和买房的短视频。",
             "采用文章中的释义、当年列项与故事转述；没有给出可定位的原视频、原作者或发布时间。",
             ["date","meaning"], "2019年的短视频热词盘点已经写出完整词形及买包买房转述。"),
            ("mid-src-taste-wrd-index-2019", "https://k.sina.cn/article_3960037780_ec09619400100m1c9.html", "full",
             "2019年12月16日的微热点流行语文章把“你品”列为其热度榜第十，条目正文另写全句“你品，你细品”。",
             "只采用微热点自身榜单的简称、名次与正文词形；热度指数不是B站弹幕量，也不是报刊或全国年度评选名次。",
             ["date","meaning"], "2019年商业热度榜的第十项是短式，不是2020年报刊名单。"),
            ("mid-src-taste-bili-singing-2020", "https://www.bilibili.com/video/BV18J41157Te/", "metadata",
             "公开索引所见稿件标2020年1月8日投稿，当前索引题名以“你品，你细品”开头，引入一段演唱。",
             "只采用索引所见题名和稿件日期；不据标题确认演唱时间、现场说过此句或标题首次写入日期。",
             ["meaning"], "索引题名使用完整词形吸引读者留意视频内容。"),
            ("mid-src-taste-bili-strange-2020", "https://www.bilibili.com/opus/386283285520628289", "full",
             "B站影视专栏页面标2020年5月6日；作者在解读角色能力的现正文用“你品～你细品～”请读者再琢磨。",
             "采用作者的现正文用语及页上日期；语句不是电影对白、作品榜单或观众弹幕。",
             ["platform_usage","date","meaning"], "站内作者使用波浪号变体引导读者留意剧情细节。"),
        )
        shared = (
            ("mid-src-words20", ["date","meaning"], "2020年12月16日《语言文字周报》当年的十大网络流行语单列“你品，你细品”；正文的买包买房场景是转述，不是原视频。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2019年12月14日数英的短视频热词文章已写出“你品，你细品”，并转述了一段以买包和买房为选择的搞笑短视频；12月16日微热点年度盘点以短式“你品”列第十，正文另写出完整句。2020年1月8日标日的一份B站演唱视频索引已见现题使用整句；5月6日标日的B站影视专栏现正文用“你品～你细品～”引导读者琢磨角色细节。2020年12月16日《语言文字周报》的十大网络流行语单列完整词形。")
        self.assertEqual(self.entry["meaning"], "让对方再想一遍细节或言外之意。也可以故作神秘、暗示有反差，或只是提醒别人别略过某个细节。")
        self.assertEqual(self.entry["notes"], "2019年短视频热词文章、商业热度盘点与2020年报刊评选各有范围和写法。买包与买房的故事保留为转述，未定位能核定该句首出时间的原视频。")
        self.assertEqual(self.entry["aliases"], ["细品"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-taste", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-taste" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class TearyEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-teary")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-teary-jp-dictionary", "https://kotobank.jp/word/%E6%B6%99%E7%9B%AE-589812", "full",
             "日语“涙目”读作なみだめ，《デジタル大辞泉》释义列出眼中含泪或正在哭的样子。",
             "仅用来比较日语词的写法与普通义；辞书不支持中文流行语首创或传播方向。",
             ["meaning"], "日语有近形普通词，不能据此把中文网络义直接定为借词。"),
            ("mid-src-teary-bangumi-busters-2012", "https://bangumi.tv/ep/193953", "full",
             "《Little Busters!》第6集讨论第4楼标2012年11月11日01:35；回帖以“游戏党泪目”开头，并说看改编剧情受感动。",
             "记录的是页面显示的回帖时间与读者自己的反应；不是动画台词、首播时间或中文最早使用。",
             ["date","meaning"], "讨论页原文把短语用于动画改编所带来的情感。"),
            ("mid-src-teary-bangumi-mushishi-2016", "https://bangumi.tv/ep/933", "full",
             "《虫师》第25集讨论第16楼标2016年8月8日23:27；回帖在提到听到配乐时写“泪目”。",
             "日期属于第16楼而非主题第一条回帖、动画首播或配乐发布时间；未换算未标明的时区。",
             ["date","meaning"], "原讨论中用该词写配乐引发的感受。"),
            ("mid-src-teary-bili-gintama-2018", "https://www.bilibili.com/opus/91355251468852578", "full",
             "B站专栏页面标2018年3月4日；作者在现正文并看两处影片画面时以“让我泪目”写感受。",
             "只采专栏作者现有文字和页面日期；不是原片台词、图片中的文字或某条弹幕。",
             ["platform_usage","date","meaning"], "这是站内作者在影评正文里的直接用法。"),
            ("mid-src-teary-guangming-2018", "https://epaper.neamco.com/gmrb/html/2018-07/20/nw.D110000gmrb_20180720_5-15.htm", "full",
             "李奉利散文刊于2018年7月20日《光明日报》第15版，正文写电视场面使作者“泪目”。",
             "只采散文的文字与刊载日期；与电视片段的内容日期、作者生平及网络用法起点分开。",
             ["date","meaning"], "报纸正文已经在描写观看感受时使用该词。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "2019年12月4日的年度弹幕结果报道列出本词，不提供该词单项发送量或首用时间。"),
            ("mid-src-2019-danmu-lens", ["meaning"], "Lens正文将“泪目”解释为受到内容触动、眼中含泪的反应；不是观众原弹幕。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "Bangumi一条2012年11月11日的讨论用“游戏党泪目”写被改编情节打动，2016年8月8日另一剧集的评论用它形容听到配乐的反应。2018年3月4日标日的B站影评现正文在对照片段时写“让我泪目”；同年7月20日《光明日报》散文也用这个词形容观看电视场面的感受。2019年12月4日年度弹幕报道列词，Lens同月正文解释其表示眼中含泪的反应。日语辞书所列“涙目”是可对照的近形词。")
        self.assertEqual(self.entry["meaning"], "用来表达看到情节、听到音乐或想起旧事后眼中含泪的感受；在弹幕里也可以只是用两个字表示自己被触动。")
        self.assertEqual(self.entry["notes"], "论坛时间属于具体评论，不是原作出版或弹幕发送日；日语词义与现代中文网络用例分列，文字相似不决定传播路径。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-teary", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-teary" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class TrueFragranceEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-true-fragrance")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-true-fragrance-mgtv-season", "https://www.mgtv.com/h/49902.html", "metadata",
             "芒果TV节目目录题为《变形计 第八季》，标“更新至2014-06-30期”，播出栏列湖南卫视与芒果TV。",
             "6月30日是该目录的更新至期次，不是“真香”场景所在期、首播日或原台词文本。",
             ["origin"], "节目季与年份由节目目录定位，场景关联由后来文字报道另证。"),
            ("mid-src-true-fragrance-v2ex-2018", "https://v2ex.com/t/431802", "full",
             "2018年2月23日发布的网站介绍题名写另一模板；同日第13条回复提到想做的一段动图并以“真香”收尾，第25条为发帖人回复当时不便加入其他动图。",
             "只采主帖和两条相关回复文字；不是节目逐字字幕，也不证明该动图已经制成或当日已有相应模板。",
             ["meaning","date"], "同日原帖说明的工具和回复中提出的“真香”动图是两个证据。"),
            ("mid-src-true-fragrance-bili-2018", "https://www.bilibili.com/video/av26544060/", "metadata",
             "稿件页标2018年7月10日16:53:08，当前标题以“真香定律”开头；现简介写角色原先辞职、后来回警局工作。",
             "只用现题与简介文字定位主题及投稿页所示时间；不据此核标题写入时间、剧情原对白或弹幕发送。",
             ["platform_usage","meaning"], "B站稿件现题用衍生词形描述另外一段剧情；页面时间不日期化题名。"),
            ("mid-src-true-fragrance-yys-template-2018", "https://www.gamersky.com/zl/201808/1084446.shtml", "full",
             "2018年8月10日报道采访动图工具开发者并记载网站最初只有“有钱为所欲为”，两天后加入王境泽模板；也提到这类表情在2018年上半年已走红。",
             "先后顺序属于报道与开发者回顾，不等于可核的模板上线日期、首张动图或转发数据总量。",
             ["date","meaning"], "工具模板先后由同期报道转述，不能用回忆推算精确上线时刻。"),
            ("mid-src-true-fragrance-jiemian-2018", "https://www.jiemian.com/article/2714024.html", "full",
             "2018年12月17日正文第10项为“真香警告”，把吃饭的前后反差归于《变形计》，并解释该词可用于自嘲或调侃前后态度反转。",
             "只采条目10文字和报道时间；报道的节目情节回顾不是完成台词校勘的原片，条目顺序也不是B站榜名次。",
             ["meaning","date"], "报道把情节和网络用法并列，不据此精确标记节目片段或词语首用。"),
            ("mid-src-true-fragrance-gztv-2019", "https://www.gzstv.com/a/5e53321a09714ff2855e0481229119a3", "full",
             "2019年7月26日文章标题写“大型‘真香’现场”，正文用“真香定律”调侃先说不看、随后追剧的观众态度。",
             "只用报道自己的题文说明衍生说法如何使用；不据文中所配内容核读个别观众原帖或确认播放统计。",
             ["date","meaning"], "现题和正文用两个衍生词形书写观剧态度反转。"),
            ("mid-src-true-fragrance-bili-haircut-2022", "https://www.bilibili.com/opus/719113912208850993", "full",
             "B站专栏页面标2022年10月20日，作者现题写“真香定律”；现正文先回顾自己写过不一定要剪某种发型，再用“转头就是真香”写自己转而尝试。",
             "这是专栏作者自己的现文及页面标注的日期；与弹幕、图片内容或词语最初在B站出现的时间无关。",
             ["platform_usage","meaning","date"], "作者在正文里直接用“真香”概括自己的反转，非转述另一条评论。"),
        )
        shared = (
            ("mid-src-annual18", ["date"], "2018年12月27日IT之家报道所录B站当年十大弹幕，第七项是“真香”；报道所列次数属于“真实”。"),
            ("mid-src-acg19", ["meaning"], "B站社区专栏在“真香”一节举“它不香吗”“它突然不香了”等相关写法；不是节目场面或最早记录。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "芒果TV的《变形计》第八季目录列湖南卫视与芒果TV，并显示更新至2014年6月30日期次；2018年媒体把梗联系到节目里王境泽先拒绝吃饭、后来称赞饭菜的反差。2018年2月23日V2EX原帖的第13条回复已用“真香”描述想制作的动图，发布工具的主帖题名则是另一模板；同年8月游研社采访工具开发者的报道说王境泽模板是随后加入的。B站一部标2018年7月10日的投稿现题把“真香定律”用在另一部剧的角色反转上；12月27日IT之家报道所列当年B站十大弹幕中，“真香”排在名单第七项。2019年贵州广播电视台把“大型真香现场”借用于观剧改观，B站2022年一篇作者专栏现正文又用“真香”写自己改选发型。")
        self.assertEqual(self.entry["meaning"], "用来调侃先拒绝或贬低，后来却喜欢、采用或享受同一事物的态度反转；“真香警告”也可提前调侃这种反转，“真香定律”是对这类反转的戏称。")
        self.assertEqual(self.entry["notes"], "节目目录的日期、表情制作工具的公开讨论、具体B站投稿的页面时间和年度榜报道日期分别对应不同记录。节目场面的准确播出日、模板的准确上线时刻与最早B站弹幕另需原始材料。")
        self.assertEqual(self.entry["aliases"], ["真香警告","大型真香现场","真香定律"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-true-fragrance", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-true-fragrance" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class WelcomeHomeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-welcome-home")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-welcome-home-ifeng-2017", "https://tech.ifeng.com/c/7eXCQhdNgg4", "full",
             "凤凰科技页面标2017年12月2日，正文电头为12月1日；报道转述11月29日往期节目恢复上线时粉丝以“欢迎回家”回应，另记11月30日更新最新一期。",
             "页面日期、电头和两次上线各有时间；报道没有提供可定位的原弹幕或发送时刻，也不对应2019年第六季恢复更新。",
             ["meaning", "date"], "词形见记者对11月29日往期恢复的转述；次日更新一期是另一事件。"),
            ("mid-src-welcome-home-sina-greetings-2006", "https://news.sina.com.cn/o/2006-06-03/02329104557s.shtml", "full",
             "新浪转载页标2006年6月3日、来源为《环球时报》；编译文章以“欢迎回家”概括迎接归乡者的善意。",
             "采用编译正文的普通写法和新浪转载日期；作者写的是无言的欢迎，不是可按故事年代回填的逐字讲话。",
             ["meaning"], "中文编译文章有现实归乡用法，与后来弹幕里的比喻分开。"),
            ("mid-src-welcome-home-aocaptain-2020", "https://www.cyzone.cn/article/593398.html", "full",
             "2020年7月12日创业邦授权转载的剁椒娱投正文，记载敖厂长7月5日发布《一个重要决定和一些真心话》宣布回归，报道列“欢迎回家”为观众回应。",
             "7月12日是转载日、7月5日是报道记载的投稿日；只采用报道转述的词形和情境，不把‘最多’作可复算统计或当作逐条发送记录。",
             ["meaning","date"], "2020年媒体正文记录短语用于欢迎创作者回归的具体用例，不以单一报道建立演变路线。"),
            ("mid-src-welcome-home-bili-bang-2022", "https://www.bilibili.com/opus/622867517457469974", "full",
             "B站作者专栏页面标2022年2月3日，现正文在写Bang以主播身份回到T1时，引“欢迎回家”作为对俱乐部欢迎措辞的转述。",
             "只采用B站专栏作者现有文字及页面日期；未据此确认俱乐部原帖、图像用字、队员引用或弹幕原件。",
             ["platform_usage","meaning","date"], "站内现文直接写出短语，作为向归队者致意的例子；出处标为作者转述。"),
        )
        shared = (
            ("mid-src-welcome-home-return", ["meaning","date"], "2019年2月2日快科技报道写第六季第五集2月1日晚在B站上线；其中的欢迎弹幕属于报道文字。"),
            ("mid-src-annual19", ["date"], "2019年12月4日年度报道列出本词；未公布本词独立发送量或可定位弹幕。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "新浪2006年6月3日转载的《环球时报》编译文章，已用“欢迎回家”形容迎接归乡者的善意。凤凰科技2017年12月2日页面（正文电头12月1日）转述粉丝以“欢迎回家”回应11月29日往期《暴走大事件》重新上线，另记11月30日更新了新一期。快科技2019年2月2日报道的是另一轮更新：2月1日晚第六季第五集在B站上线，报道转述了同一句观众弹幕；12月4日年度弹幕结果也列出此项。创业邦2020年7月12日所转载的剁椒娱投文章，又记载观众用它回应敖厂长7月5日发的回归视频。2022年2月3日标日的B站电竞专栏现正文，还把“欢迎回家”引作俱乐部欢迎Bang回来的措辞。")
        self.assertEqual(self.entry["meaning"], "本是迎接归来的人；在弹幕里借回家的说法欢迎熟悉的节目、创作者或角色再出现，也能借来欢迎重返团队的人。")
        self.assertEqual(self.entry["notes"], "2017年报道区分往期恢复和最新一期更新，2019年报道另记第六季恢复更新；二者均为报道转述。普通问候、创作者回归、B站年度榜与专栏现文各有语境，原弹幕发送时间和网络用法首见仍待核。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-welcome-home", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-welcome-home" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class WerewolfEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-werewolf")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-werewolf-youyouxia-2018", "https://www.sohu.com/a/254592360_100204787", "full",
             "2018年9月18日页面刊载的解说以“比狠人再狠一点”解释整句，并把一个微博段子追溯至2018年8月24日。",
             "只采当时解说原文；8月24日是作者对段子的归因，未据文字确定原微博、转发数或首创。",
             ["meaning","date"], "可读页面的刊日是9月18日；8月24日属于对另一篇帖子的转述。"),
            ("mid-src-werewolf-vista-2018", "https://www.sohu.com/a/257941774_220034", "full",
             "2018年10月6日正文直接写“是个狼人”，解释“狼”比“狠”多一点，并把“狼火”“狼灭”分为加码说法。",
             "指向文章自己的字形解释，不把配图当首发证据，也不把列出的变体全部当作同义词。",
             ["date","meaning"], "同期文章分别解释本词和加码写法；这些不是狼人杀角色。"),
            ("mid-src-werewolf-taptap-guide-2019", "https://www.taptap.cn/moment/15202443700732397", "full",
             "《闪烁之光》攻略页标2019年2月22日；作者现正文‘编后絮语’用“是个狼人”形容自己完成费工的攻略。",
             "记录的是帖主现有文字和页面日期，不是游戏对白、角色名字、评论或单句的写入时间。",
             ["date","meaning"], "词语也可用在带自嘲的自评，不仅调侃别人。"),
            ("mid-src-hanyp-annual2019-cp", "https://www.cp.com.cn/Content/2019/12-20/1605321564.html", "full",
             "商务印书馆2019年12月20日的揭晓报道将“是个狼人”列在12月2日发布的年度十大网络用语，并与另行发布的年度十大流行语、十大新词语分列。",
             "12月20日是揭晓报道的日期；12月2日是相应名单的发布日期，不是词语首用日、B站年度榜或站内发送量。",
             ["date"], "主办方原文核对年度十大网络用语入选范围。"),
        )
        shared = (
            ("mid-src-acg19", ["meaning","platform_usage","date"], "2020年1月10日标日的B站作者现正文设“是个狼人”一节，说明增一点的字形和意外地厉害的用法；非平台榜或弹幕记录。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                actual_supports = source["supports"]
                if sid == "mid-src-hanyp-annual2019-cp":
                    actual_supports = actual_supports.split("。", 1)[0] + "。"
                self.assertEqual((actual_supports, source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2018年9月18日搜狐所载悠游侠文章已写出整句，解释为比狠人再狠一点；文中把一个微博段子归到8月24日，这一日期属于文章转述。同年10月6日《Vista看天下》解释“狼”比“狠”多一点的字形玩笑，并列出逐级加强的“狼火”“狼灭”。2019年2月22日标日的TapTap攻略现正文用“是个狼人”自嘲写攻略很费劲。商务印书馆当年12月20日的“汉语盘点”报道载明，12月2日发布的十大网络用语收录整句。2020年1月10日标日的B站专栏现文另设“是个狼人”一节，解释可用于调侃别人意外地厉害。")
        self.assertEqual(self.entry["meaning"], "把“狠”换成多一点的“狼”，用字形玩笑夸张地赞叹或调侃某人特别厉害、敢做或做得出人意料；也可自嘲，与狼人身份无关。")
        self.assertEqual(self.entry["notes"], "转述中的微博日期、可直接阅读的文章日期和年度榜发布时间分别记载；站内作者的词义解说不确定平台上的首次发布或传播起点。")
        self.assertEqual(self.entry["aliases"], ["比狠人多一点"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-werewolf", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-werewolf" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class XiEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-xi")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-xi-moe-dictionary", "https://dict.concised.moe.edu.tw/dictView.jsp?ID=26448&la=0&powerMode=0", "full",
             "“囍”条注音为xǐ，释为两个“喜”并写的结婚用字，俗称“双喜”。",
             "只采用字形、读音和普通婚庆义；不据辞条推断弹幕语义或起源日期。",
             ["meaning"], "传统用字与网络配对用法是两个层次。"),
            ("mid-src-xi-palace-bowl", "https://www.dpm.org.cn/collection/ceramic/227022.html", "full",
             "故宫博物院藏品说明将红釉开光金囍字碗定为清同治，并注明碗内描金“囍”及同治皇帝大婚用途。",
             "藏品登记证明具体器物和婚庆纹饰，不把同治年间当作此字始造或弹幕出现的年代。",
             ["meaning"], "清代婚庆实物的文本登记，与弹幕起点无关。"),
            ("mid-src-xi-nmh-exhibit", "https://journal.nmh.gov.tw/marriage/page1.html", "full",
             "馆藏展览现文把王安石造“囍”的故事列为传说，另以建筑、器物、织品中的图样说明日常和婚嫁喜庆用法。",
             "只采用馆方展览文字的民俗说明，不以传说补写首创人物、时代或确定日期。",
             ["meaning"], "展览区分传说与物证，并非对最早字形的定年。"),
            ("mid-src-xi-acgx-2017", "https://www.jiemian.com/article/1831629.html", "full",
             "2017年12月21日界面刊载的ACGx文章称年度评选综合使用次数、视频分布、文化意义，正文还写到观众对认可或冷门配对同框的反应。",
             "只采用报道的评选说明和弹幕语境；年度结果不等同于按纯频次排序，不把文章的传说或角色组合当作可核的第一条弹幕。",
             ["date","meaning"], "媒体文章区分选择指标和配对用法，未提供可单独复核的弹幕发送记录。"),
            ("mid-src-xi-netease-catalog", "https://music.amazon.com/albums/B0D7TTLM9V", "metadata",
             "Amazon Music音乐目录另列葛东琪的同名《囍》，页面日期为2020年1月21日，版权行列网易云音乐。",
             "取目录题名、歌手、所列日期与版权行作同名区分；不据目录作首次发行考证，不采用录音、歌词或封面。",
             ["meaning"], "这是同名歌曲，不是2017年年度弹幕的来源。"),
            ("mid-src-xi-qlwb-2021", "https://epaper.qlwb.com.cn/mobile/qlwb/PDF/20211202/A11.pdf#page=1", "full",
             "2021年12月2日《齐鲁晚报》A11版回顾2017年“囍”弹幕，正文区分对喜欢配对的欢喜与对出人意料配对的调侃。",
             "年份分别指评选年度和报刊刊日；回顾不提供早期可核单条弹幕、各用法的频次或配对关系事实。",
             ["meaning"], "报刊回顾说明“囍”也可用来调侃意外组合，并非每次都在认真认可配对。"),
        )
        shared = (
            ("mid-src-annual17", ["date","meaning"], "2017年12月20日报道据B站称“囍”出现218,062次，并把用法从团圆场景联系到配对同框；不是其他入选词的计数或逐条弹幕。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "《国语辞典简编本》把“囍”释为婚庆用字；故宫博物院所藏清同治红釉开光金囍字碗也有相应纹饰。2017年12月20日的成都高新报道记载“囍”当选B站当年年度弹幕，转述站方统计称该字出现218,062次，并说明从故事团圆到观众认可的配对同框的用法。次日界面刊载的ACGx原文说明评选还考虑视频分布和文化意义；2021年《齐鲁晚报》另把这个字用于调侃意外配对的情境列入回顾。")
        self.assertEqual(self.entry["meaning"], "两个“喜”并写的婚庆吉祥字；在弹幕里可借它庆祝角色重逢或观众喜爱的配对同框，也可调侃意外出现的配对。")
        self.assertEqual(self.entry["notes"], "器物年代属于婚俗实物；年度评选、转述统计和配对用法是不同资料。可定位的站内原文或弹幕条目及网络用法的起点仍待补证。馆方把王安石故事列为传说，音乐目录另有同名歌曲。")
        self.assertEqual(self.entry["aliases"], ["双喜","成双为喜"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-xi", "partial", ["origin","platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-xi" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class YouthEndEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-youth-end")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-youth-end-bili-show-2020", "https://www.bilibili.com/video/av968826586/", "metadata",
             "B站稿件页标2020年7月15日；现题含“爷青结”，现简介把它写作网友对公开消息的反应。",
             "只采用页面投稿日期、现题及作者现简介；简介转述不定位网友原评论、发送时间、标题写入时刻或视频对白。",
             ["platform_usage"], "现题直接呈现缩略式，简介所述网友反应由作者转述。"),
            ("mid-src-youth-end-ttb-2018", "https://www.ttb0571.com/content/2018-05/22/018777.html", "full",
             "2018年5月22日《体坛报》A8版回顾上一年S7半决赛，转述一段归于Uzi的微博用语“我的青春结束了”。",
             "采用2018年报纸可见转述，不把近义的“我”字句当作“爷的青春结束了”或“爷青结”，不由回顾确认微博原件、退役时间或缩写起点。",
             ["meaning"], "可读纸媒回顾提供相关电竞语境，原文只给近义句。"),
            ("mid-src-youth-end-bili-fairytale-2020", "https://www.bilibili.com/video/BV1Si4y1t7fY/", "metadata",
             "公开稿件索引标2020年4月25日投稿，索引所见标题写“爷的青春结束了”，简介末段写“妖尾完，爷青结”。",
             "只采用索引所见投稿日期、现题与简介；不把投稿日期当成描述写入、动画完结、片中对白或弹幕发送的时间。",
             ["meaning"], "同一稿件的索引标题和简介截取到完整句与缩写，不能给写入日定年。"),
            ("mid-src-youth-end-hupu-2020", "https://m.hupu.com/bbs/35773828.html", "full",
             "2020年6月3日退役话题页面‘这些回复亮了’所见一条同日回帖，原文为“爷的青春结束了”。",
             "只取该条回复及其所在话题；回复者不是主帖转录发言的选手，不复制个人资料或主帖的无关内容。",
             ["meaning","date"], "论坛用户在告别场景直接写完整形式，非缩略式，也非选手原话。"),
            ("mid-src-youth-end-bili-animation-2020", "https://www.bilibili.com/opus/442273290942730937", "full",
             "B站动画专栏页面标2020年10月4日；现正文‘旋律重启’一节结尾用“爷青回”与“爷青结”共同提问读者如何看续作。",
             "只采用撰文者现有文字和页面日期，不把提问当成任何观众的逐字弹幕、作品对白或续作首播证据。",
             ["platform_usage","meaning","date"], "站内专栏作者用两个方向相反的短式讨论续作。"),
            ("mid-src-youth-end-xinmin-2020", "https://newsxmwb.xinmin.cn/wentihui/wtht/2020/12/12/31862768.html", "full",
             "2020年12月12日《新民晚报》原文释“爷青结”为“爷的青春结束了”，报道《我为歌狂2》有些观众用本词回应变化，并把当年B站年度弹幕另列为“爷青回”。",
             "只采报道正文的释义和使用情境；不是逐条弹幕或该词获评年度结果的证据。",
             ["meaning","date"], "同一续作可以得到相反的两种怀旧反馈，报道没有把两者合成一个词项。"),
        )
        shared = (
            ("mid-src-words20", ["meaning","date"], "2020年12月16日的《语言文字周报》报道在入选项“爷青回”下另释“爷青结”；本词不是该榜单独的入选项。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2018年5月22日《体坛报》以“我的青春结束了”转述一段归于Uzi的赛后微博文字，所录不是“爷青结”原句。标2020年4月25日的B站混剪索引现题用完整句，索引简介则使用缩略式。同年6月3日虎扑一条实见回帖用完整句向退役选手告别，与主帖转录的选手发言分列。B站标7月15日的稿件现题用“爷青结”，现简介转述网友的反应。10月4日标日的B站动画专栏现正文用“爷青结”与“爷青回”对照讨论续作，12月12日《新民晚报》报道了同一续作中的两种观众反应。12月16日《语言文字周报》榜单报道在“爷青回”条下解释“爷青结”，没有将它另列为十项之一。")
        self.assertEqual(self.entry["meaning"], "“爷的青春结束了”的缩略。熟悉的人或事物告别、完结或变了样时，可用来感叹怀念的一段时间过去了；也可夸张调侃出乎意料的变化。")
        self.assertEqual(self.entry["notes"], "报刊转述的近义句、论坛回帖里的完整句、稿件现题或现简介中的缩略语及B站专栏现文分别记载。B站2020年年度弹幕与《语言文字周报》单列的是“爷青回”，该入选及次数不用于“爷青结”。")
        self.assertEqual(self.entry["aliases"], ["爷的青春结束了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-youth-end", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-youth-end" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])

class YouthReturnEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-youth-return")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-youth-return-bili-cake-index-2020", "https://www.bilibili.com/video/BV1zp4y1X7Nd/", "metadata",
             "公开索引所见稿件标2020年4月30日投稿，现题同时写出复做动画中点心和“爷青回”。",
             "只采用索引所见标题和稿件日期，不据之确认标题写入时间、动画对白、原片内容或弹幕发送。",
             ["meaning"], "索引保存与童年动画再现相关的稿件标题。"),
            ("mid-src-youth-return-taptap-mining-2020", "https://www.taptap.cn/moment/35290281033074535", "full",
             "TapTap《冒险与挖矿》公告页面标2020年7月23日，现题写“爷青回”；现正文用“爷的青春回来了”欢迎老玩家重聚。",
             "7月23日是公告页日期，7月30日是当时公告所计划的公测日期；不据此确定实际开服时刻、首创或站内弹幕。",
             ["meaning","date"], "宣传题名与正文成对使用缩略语和完整句。"),
            ("mid-src-youth-return-taptap-inuyasha-2020", "https://www.taptap.cn/moment/58261566130225188?group_id=191166", "full",
             "TapTap页面标2020年9月24日，现正文在回顾看见犬夜叉相关动画新作预告、想起以前追番时直接写“爷青回”。",
             "采用TapTap贴主现文与页面日期；观看预告和B站有关的叙述不是可定位的一条B站弹幕、预告原话或原片日期。",
             ["meaning","date"], "可见作者自己为童年动画的延续感到惊喜。"),
            ("mid-src-youth-return-baidu-annual-2020", "https://www.ithome.com/0/522/570.htm", "full",
             "2020年12月2日报道列“爷青回”为百度沸点年度流行语之一，并说明盘点基于搜索和资讯浏览资料。",
             "只采百度沸点公布的榜单类别及入选；此榜的搜索热度与B站弹幕或纸媒语词榜不同。",
             ["date"], "这是一份独立的传播节点，不提供用语首发信息。"),
            ("mid-src-youth-return-bili-animation-2022", "https://www.bilibili.com/opus/720987587413540921", "full",
             "B站专栏页面标2022年10月25日，作者现题用“爷青回”，题下现文回顾陪伴童年的动画并列出作品。",
             "词形位于现专栏标题，不是任一动画台词、正文所列作品的出版记录、画面或逐条弹幕。",
             ["platform_usage","meaning","date"], "可核B站作者本人用这三个字给怀旧动画回顾命名。"),
        )
        shared = (
            ("mid-src-annual20", ["date","meaning"], "2020年12月1日IT之家报道将“爷青回”列年度弹幕第一并记出现5,420,359次；此处引用的是报道次数口径，不作去重人数或其他词项计数。"),
            ("mid-src-words20", ["meaning","date"], "2020年12月16日报道将“爷青回”作为《语言文字周报》入选项，解释它对应“爷的青春又回来了”；附释的“爷青结”不是单列入选项。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "标2020年4月30日投稿的B站烘焙稿索引，所见标题用“爷青回”配合复做《梦色蛋糕师》里的点心。7月23日标日的TapTap游戏公告现题和正文分别用缩略语与完整句迎接《冒险与挖矿》回归；9月24日一条TapTap玩家帖现文则用缩略语感叹看到熟悉动画的新作预告。12月1日B站年度弹幕发布的同期报道列“爷青回”为第一，IT之家报道记5,420,359次；12月2日百度沸点报道、12月16日《语言文字周报》报道另收录该词。2022年10月25日标日的B站动画专栏现题仍用它引入回顾童年作品的专栏正文。")
        self.assertEqual(self.entry["meaning"], "“爷的青春（又）回来了”的缩略。熟悉的作品、人物、旋律或经历重新出现时，用它表达怀旧和重逢的欣喜；与为告别或变化感慨的“爷青结”相对。")
        self.assertEqual(self.entry["notes"], "站内年度榜、百度搜索热度和报刊评选是三种不同的记录；媒体转述的次数不作为去重用户数、按变体分计的数据或“爷青结”的统计。索引所示投稿日不等于标题写入时间。")
        self.assertEqual(self.entry["aliases"], ["爷的青春回来了","爷的青春又回来了"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-youth-return", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-youth-return" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class Esports4396EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-4396")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-4396-riot-worlds-2016", "https://na.leagueoflegends.com/en/featured/relive-worlds-2016", "full",
             "赛事方回顾在Quarterfinals下列ROX对EDG，显示ROX以3比1胜出。",
             "只据赛事实况回顾中的轮次、对阵与系列比分；不以系列比分代替第4局选手统计，不从回顾推定数字何时成为梗。",
             ["origin"], "确认是四分之一决赛，而非四强半决赛。"),
            ("extra-src-4396-gol-game4-2016", "https://gol.gg/game/stats/4688/page-fullstats/", "full",
             "独立赛事数据页标2016年10月16日和QF；第4局表中Clearlove使用盲僧打野，其Total damage to Champion为4396。",
             "数据页所示日期未标时区；4396是该选手在此局的对英雄伤害，不是每分钟伤害、其他目标伤害、整轮或全职业统计。",
             ["origin","date"], "直接按英雄、选手、位置和数据行交叉定位该数字。"),
            ("extra-src-4396-inven-preview-2016", "https://www.invenglobal.com/datalab/articles/82/worlds-2016-quarterfinals-day-3-rox-tigers-vs-edward-gaming", "full",
             "页面标2016年10月15日，预告ROX对EDG为第三组四分之一决赛，对阵的预定观赛时间按PDT标10月15日、按CEST和KST标10月16日。",
             "此为系列赛的赛前预告；两种日历日期按报道所列时区呈现，不以预告时刻断言第4局开始时间或首次使用该数字。",
             ["date"], "第三组四分之一决赛是对阵顺序，并非第3局。"),
            ("extra-src-4396-sina-2016", "https://games.sina.com.cn/yxbk/wy/lol/2016-10-17/doc-ifxwvpaq1491553.shtml", "full",
             "2016年10月17日的报道把上一次EDG对ROX比赛的盲僧输出数字与网民调侃联系起来。",
             "采用该日刊文里对数字含义和早期传播的表述；不复述对选手的评价，不将所指直播或网上评论指认为B站原弹幕。",
             ["meaning","date"], "当天刊文已解释作为调侃的数字用法；它不是首帖。"),
            ("extra-src-4396-bili-2018", "https://www.bilibili.com/opus/192791701708882034", "full",
             "B站专栏页面标2018年12月2日，现正文第3节标题为“4396”，作者同时解释所指比赛和用于形容其他低迷表现的扩展用法。",
             "只使用第3节的作者现文作为明确的站内文本；不采用其全网流行程度判断、邻段材料或配图，不把专栏当成2016年站内弹幕。",
             ["platform_usage","meaning"], "这是站内作者的回顾和用法说明，不是早期弹幕的转录。"),
        )
        shared = (
            ("extra-src-sina-lpl", ["meaning"], "2017年的赛事文化回顾再次把数字与具体对阵联系起来；不采用文章评价。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         ("2016", "year", "uncertain"))
        self.assertEqual(origin["summary"], "Riot的赛事回顾把ROX对EDG列入2016年全球总决赛四分之一决赛，比分为3比1。Games of Legends第4局数据表在Clearlove的盲僧栏记录4396点对英雄伤害，页面标10月16日；同期Inven赛前预告把同轮对阵排在太平洋夏令时间10月15日、中欧和韩国当地时间10月16日。10月17日新浪游戏报道已解释观众怎样借这个数字调侃赛场表现；2018年12月2日标日的B站专栏第3节以该数字为标题，并说明已有人把它借来评价其他比赛表现。")
        self.assertEqual(self.entry["meaning"], "《英雄联盟》赛事语境里，指EDG选手Clearlove（厂长）使用盲僧在一局比赛打出的4396点对英雄伤害；后来也被借来调侃这一局或其他选手在一整局里输出偏低。")
        self.assertEqual(self.entry["notes"], "4396是第4局对英雄伤害总计，不是每分钟伤害、整轮累计或职业生涯表现。比赛的数据与日期、早期报道和B站作者的回顾各指不同记录；现有材料给出数字出处，不定位最初的玩梗帖或站内弹幕。")
        self.assertEqual(self.entry["aliases"], ["厂长4396"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-4396", "partial", [], "year"))
        cells = [c for c in result["cells"] if "extra-4396" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [(2016, "esports")] )

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class Esports7777EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-7777")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-seven-bili-title-2018", "https://www.bilibili.com/video/av21840245/", "metadata",
             "B站稿件标2018年4月8日投稿，现题用三个7描述厂长复出时的弹幕，现简介也写到厂长上场。",
             "采用公开稿件现题、现简介和页面所示投稿日；标题是作者对弹幕的描述，不是原弹幕，投稿日不等于题名写入日。",
             ["meaning"], "这里是站内稿件现题的三个7，与报道中四个或六个7的形式分开。"),
            ("extra-src-seven-riot-roster-2017", "https://na.leagueoflegends.com/en/featured/worlds-2017-meet-the-teams/", "full",
             "赛事方2017全球总决赛阵容在Edward Gaming节列Clearlove7为JUNGLE。",
             "赛事方当届阵容确认ID及职业位置，不提供第一次改用ID的具体日子、理由或数字梗首帖。",
             ["date"], "2017年是赛事方阵容所见ID的年份。"),
            ("extra-src-seven-sgamer-2018", "https://www.sgamer.com/news/201807/25299.html", "full",
             "2018年7月27日报道正文写赛事间歇播放厂长广告时有人刷“7777”，并把数字与Clearlove7相联系。",
             "采用正文记下的四个7和应援语境；同篇绝地求生段落另写“7”和“77”，不能把该段改称原始四字形弹幕或定位到B站。",
             ["meaning","date"], "现可核的早期见证是带日期的报道文字，不是广告对白或弹幕原件。"),
            ("extra-src-seven-jstv-2019", "https://news.jstv.com/a/20190222/1550841749634.shtml", "full",
             "荔枝网页面标2019年2月22日，转载腾讯体育报道，以六个7记录同日EDG对苏宁前后直播间观众欢迎Clearlove回归的用法。",
             "采用六个7的文字报道及该语境；不采用报道估算的刷屏比例，不指定其中任一平台为原帖或首用。",
             ["meaning","date"], "与Inven Global报告同一对阵的不同书写长度，不合并为同一条弹幕。"),
            ("extra-src-seven-bili-2021", "https://www.bilibili.com/opus/590736411856475234", "full",
             "B站专栏页面标2021年11月8日；现正文讨论“7的意志”时明确连上Clearlove7，并将“7777公里”用作庆祝EDG夺冠的玩笑。",
             "采用这一节的作者现文，只作数字7的派生用法；不是严肃的地理距离、原始应援或弹幕原件。",
             ["meaning","platform_usage"], "此处见证站内作者自己使用四个7做延展，不当成直播评论。"),
        )
        shared = (
            ("extra-src-sina-lpl", ["meaning","date"], "2017年6月27日回顾将Clearlove7与昵称“7酱”“赛文哥”联系起来；此段不记录四个7的首例。"),
            ("extra-src-seven-inven", ["meaning","date"], "2019年2月25日周报的Suning vs EDG节用四个7记录应援；日期是刊日，不是该场比赛或弹幕的发送日期。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "Riot的2017全球总决赛阵容把EDG打野列为Clearlove7，同年6月27日新浪游戏在回顾中把这个ID与“7酱”“赛文哥”联系起来。标2018年4月8日投稿的B站稿件现题以三个7写厂长复出；2018年7月27日SGamer报道用四个7记录厂长广告在比赛间歇播出时的弹幕应援。2019年2月22日荔枝网转载的腾讯体育报道用六个7写厂长归队时的直播反应，2月25日Inven Global周报用四个7报道观众在EDG对苏宁时欢迎他归队。页面标注2021年11月8日的B站专栏则把“7777公里”写成数字7与EDG相关的庆祝玩笑。")
        self.assertEqual(self.entry["meaning"], "《英雄联盟》LPL语境中，把多个7连写，用来指代厂长Clearlove，也能表达欢迎、应援或调侃。数字取自他在2017年使用过的ID Clearlove7，连写几个7随用例而异；不是比赛伤害计数。")
        self.assertEqual(self.entry["notes"], "2017年对应选手ID，2018年的B站日期是稿件投稿日，2018年和2019年的媒体日期是刊日。B站专栏的里程是作者的玩笑。首次应援弹幕和改名动机仍待考。")
        self.assertEqual(self.entry["aliases"], ["7777777","777777"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-7777", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "extra-7777" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class EsportsIgNbEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-ig-nb")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-ig-thepaper-2018", "https://m.thepaper.cn/newsDetail_forward_2591187?hotComm=true", "full",
             "2018年11月3日同日赛事新闻正文报道中国iG在韩国仁川举办的S8决赛以3比0战胜FNC并夺冠。",
             "只采比赛日期、地点、对阵与成绩；报道所说刷屏不当成逐条口号或最早起源。",
             ["date"], "为冠军事件定日，不为完整口号或站内语料定日。"),
            ("extra-src-ig-tsinghua-2018", "https://qxcm.tsjc.tsinghua.edu.cn/pc/folder120/folder129/2018-11-23/1024.html", "full",
             "《清新时报》页面标2018年11月；正文开头记述2018年11月3日傍晚宿舍欢呼，并写出完整的“IG牛逼”。",
             "页面刊期只标年月；11月3日是正文叙述的场景日期，不是文章刊日。本文记载所述场景和口号，不定位具体喊话者、首次用语或B站素材。",
             ["date","meaning"], "校园报道记述了11月3日宿舍庆祝场景及其中的完整口号。"),
            ("extra-src-ig-bili", "https://www.bilibili.com/video/BV1nb411w7GH/", "metadata",
             "既有登记和公开索引显示稿件投稿日期为2018年11月3日，索引所见简介用小写的“ig牛逼”。",
             "仅采索引所见稿件元数据；不据投稿日判定简介写入时间，不借标题核对地点，不采音画或弹幕。",
             ["meaning"], "索引简介的词形不是可定位的原话或弹幕。"),
            ("extra-src-ig-bili-column-2018", "https://www.bilibili.com/opus/182997432520259714", "full",
             "B站专栏页面标2018年11月6日，作者现正文在总结夺冠时写出“iG牛逼”，用于直接祝贺。",
             "只采用现正文中的作者用词与页面日期；不采用文中图片、视频、截图或他人互动，不用刊日证明首发或词语写入时间。",
             ["platform_usage","meaning"], "站内文字作者的庆贺，不是配图中文字或弹幕原记录。"),
            ("extra-src-ig-v2ex-2018", "https://hk.v2ex.com/t/505775?p=2", "full",
             "页面标2018年11月8日的推广帖，开头在模拟对话中将“IG 牛逼”与“埃及牛逼”并写，笑话建立在误听上。",
             "所见内容是作者在推广帖子中演绎的误听，不当成真实当事人的逐字记录、领事机构的原帖或第一例。",
             ["meaning"], "与国名的谐音已有明确、带页面日期的公开文字用例。"),
            ("extra-src-ig-17173", "https://news.17173.com/content/12102018/060032884_all.shtml", "full",
             "2018年12月10日盘点在“xxx牛逼”项下依次举RNG、LPL的2018年5月庆祝语和后来S8夺冠庆祝的“IG牛逼”，并写句式此前已有。",
             "采用编辑盘点对句式、不同赛事和庆祝例的分列；“IG牛逼”不是独立评出的一项，报道不能确定一般句式起点或某条弹幕。",
             ["meaning"], "游戏编辑盘点收录一般句式，援引的口号是盘点中的例子，不是官方奖项。"),
        )
        shared = (

        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2018年11月3日澎湃新闻同日报道iG在韩国仁川以3比0战胜Fnatic获S8冠军；《清新时报》一篇页标2018年11月的文章在11月3日傍晚宿舍欢呼的叙述中写出完整口号。标11月3日投稿的B站宿舍稿索引显示该词在简介中，11月6日标日的B站专栏作者则在现正文结尾用“iG牛逼”祝贺夺冠。11月8日标日的V2EX推广帖用“埃及牛逼”模拟听错；12月10日17173盘点还并列了更早的RNG、LPL同句式庆祝语。")
        self.assertEqual(self.entry["meaning"], "给《英雄联盟》iG战队喝彩的直白说法，常联系2018年世界赛夺冠；“IGNB”“IG牛批”是避写，“埃及牛逼”把队名听成国名来开玩笑。")
        self.assertEqual(self.entry["notes"], "2018年11月3日是夺冠日和校园报道所述庆祝日；完整口号的起点仍待考。B站索引所见词形属于稿件现简介。有关现场录音、观众弹幕和领事机构原帖的说法需要各自的原始记录。")
        self.assertEqual(self.entry["aliases"], ["IGNB","iG牛逼","IG牛批","埃及牛逼"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-ig-nb", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "extra-ig-nb" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class EternalGodEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-eternal-god")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-eternal-god-bili-s1mple-title-2020", "https://www.bilibili.com/video/av88121920/", "metadata",
             "B站稿件标2020年2月11日投稿，现题用“永远滴神”称赞S1mple，并把2019年作为集锦所述年份。",
             "只采用现题和页面所示投稿日。2019年指题名所述内容年份；投稿日不证明题名写入时刻。此稿不涉及乌兹原直播的时间。",
             ["meaning"], "站内稿件现题的称赞对象是S1mple，和乌兹的LPL用法分别记载。"),
            ("mid-src-eternal-god-bili-pgr-2020", "https://www.bilibili.com/read/cv4962696/", "full",
             "B站专栏页面标2020年3月5日，文末为同日落款；作者在现正文结尾用“永远滴神”称赞游戏角色。",
             "采用作者现文、页面标注及正文落款；词形来自作者自己的评语，不是Uzi原话、游戏对白或弹幕。",
             ["meaning","platform_usage","date"], "提供把完整用语套到其他游戏角色的早期站内文字，区别于乌兹原故事。"),
            ("mid-src-eternal-god-reddit-2020", "https://www.reddit.com/r/leagueoflegends/comments/fix5qc/", "full",
             "2020年3月的玩家帖在RNG. UZI段把这一称呼翻译为the eternal god，并并列用于Uzi与Betty等的例子。",
             "文中选手段用英语释义；只据作者的用法说明，不把其说法当作原始直播、站内弹幕或另一份中文出处。",
             ["meaning","date"], "保留翻译传播的原帖；B站观看指南与举例不能合并为一条B站原弹幕。"),
            ("mid-src-eternal-god-wanplus-2020", "https://wanplus.cn/article/285248.html", "full",
             "2020年3月16日报道译述Reddit帖子，RNG.Uzi段使用“乌兹，永远滴神”，也展示句子可套到其他选手。",
             "此页是同一Reddit内容的中文报道与译述，不作为独立发生的直播事件，不使用评论区内容。",
             ["meaning","date"], "确切中文词形见这一译述的正文，不回填到英文原帖。"),
            ("mid-src-eternal-god-dumou-2020", "https://m.thepaper.cn/newsDetail_forward_7698872", "full",
             "2020年6月4日刊文开头用“乌兹，永远滴神”表述在当年春季LPL圈的调侃。",
             "只采正文开头的词形与使用语境；不据文章判断最早时间、具体开播比赛或站内弹幕，也不使用其他人物材料。",
             ["meaning","date"], "刊文正文早已写出完整句，并解释其调侃语境。"),
            ("mid-src-hanyp-annual2021-net-cp", "https://www.cp.com.cn/Content/2021/12-08/1508424782.html", "full",
             "商务印书馆于2021年12月8日刊文，记国家语言资源监测与研究中心于12月6日发布年度十大网络用语。榜单列YYDS、破防、绝绝子、躺平、伤害性不高，侮辱性极强和我看不懂，但我大受震撼。分项解读给出缩写、用法与例子；「致敬」见报道正文的评述。",
             "12月6日是全国网络用语榜公布日，12月8日是这篇官网报道的刊发日。榜单采用缩写YYDS和短形「破防」，「致敬」仅见报道正文。材料用于全国榜单与词义查考；B站年度弹幕、原作原句和首用时间属于独立证据范围。",
             ["meaning","date"], "同题关联条目YYDS用来区分后来的缩写泛用阶段，不把榜单日期移作原话出处。"),
        )
        shared = (
            ("mid-src-yyds-bili", ["meaning"], "2020年5月25日是页面所列投稿日；现标题用“乌兹！永远滴神”，不把重播的标签写成原直播信息。"),
            ("mid-src-yyds-retrospective", ["meaning"], "2021年10月21日文章把完整句回顾性归于山泥若解说2019年RNG对CG；这只是后来报道的具体场次归因。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "标2020年2月11日投稿的B站稿件现题用“永远滴神”称赞S1mple，题中的2019年指集锦所述年份。B站《战双帕弥什》专栏页面标2020年3月5日，文末同日落款，作者在现正文用完整词形称赞游戏角色。3月的Reddit玩家帖用英语解释乌兹称呼及套用句式，3月16日玩加电竞以中文转述同一帖子，正文写出完整句。5月25日标作投稿日期的B站重播稿所见标题也写出完整句；6月4日《毒眸》刊文则用它解释2020年春季电竞社区的用法。2021年10月21日回顾将乌兹一例归到山泥若解说2019年RNG对CG，12月6日“汉语盘点2021”发布的年度十大网络用语收录的是缩写YYDS。")
        self.assertEqual(self.entry["meaning"], "用来夸人或作品特别出色，有时也夸张到带反讽。电竞社区的完整句常用来夸Uzi（乌兹）；同一句式也会换成其他选手、角色或作品。后来常写成“永远的神”或缩写YYDS。")
        self.assertEqual(self.entry["notes"], "游戏集锦现题、站内专栏、双语传播、重播稿现题和年度缩写榜单分别记录不同材料；重播稿日期不等于原直播日期。2019年场次是后来的报道归因，现有材料不定位完整原直播或首次发言。")
        self.assertEqual(self.entry["aliases"], ["乌兹永远滴神","永远的神","yyds"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-eternal-god", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-eternal-god" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class FamousSceneEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-famous-scene")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-famous-scene-itmedia-2001", "https://www.itmedia.co.jp/mobile/news/0111/01/janime.html", "full",
             "标2001年11月1日更新的日文报道介绍动画服务内容，用“名場面”指可观看的《世界名作劇場》选段。",
             "这是日文报道中用语的记录，网页的更新日不代表服务首次对外使用该词、中文借用日或任何具体动画原播日。",
             ["meaning", "date"], "作为中文材料之外的早期日文实词用例，不填写中文起源。"),
            ("mid-src-famous-scene-4gamer-2012", "https://www.4gamer.net/games/175/G017557/20120814009/", "full",
             "2012年8月14日的日文稿在战斗画面文字说明中，用“名場面”标记游戏还原的一段动画，图注同时提到喜美及“高嶺舞”。",
             "只取相应的图注文字，本文同节段落也用“名シーン”；题内2013年日期为所报的计划发售日，与该稿文字刊日不同。",
             ["meaning", "date"], "可和巴哈姆特明确链接的授权中文稿比对同一图注。"),
            ("mid-src-famous-scene-gnn-2012", "https://gnn.gamer.com.tw/detail.php?sn=69520", "full",
             "中文页面标2012年8月15日，经4Gamer授权转载，和原稿对应的喜美图注同样用“名場面”指动画片段的还原。",
             "这是能定位到原稿的同一报道文字链；只采中文图注和刊日，不把两版算成两个独立传播事件，不据它定中文第一例。",
             ["meaning", "date"], "繁体中文译文已采用同形，不推断更早中文译用或平台传入路径。"),
            ("early-src-liangyifeng-bili-game-2019", "https://www.bilibili.com/opus/281618467274514923", "full",
             "标注2019年7月29日的B站专栏现正文第12条用“我有特别的朗诵技巧”介绍其在游戏剧情中的借用，并把它联系到朗诵表演后的说明。同篇另一段用“名场面”称电影《美人鱼》的一段情节。",
             "只确认作者现有正文和所作归因；不把专栏当成游戏官方台词校对、朗诵原声转录或B站首用。",
             ["meaning", "platform_usage"], "页面标2019年7月29日，专栏作者现文用“名场面”称电影片段。"),
            ("mid-src-famous-scene-bili-meta-2018", "https://www.bilibili.com/video/av33978432/", "metadata",
             "B站稿件页标2018年10月16日投稿，现题和现简介都用“名场面”指动画选段。",
             "采用稿件现题、现简介和页面所示投稿日；投稿日不用于判定标题或简介何时写入，不采用视频、截图或弹幕。",
             ["meaning"], "作者现题和现简介的用语与投稿日期分别记载。"),
        )
        shared = (
            ("mid-src-annual19", ["date"], "2019年12月4日报道确认该词进入B站年度十大弹幕热词；榜首及登载的单词发送次数属于AWSL。"),
            ("mid-src-2019-danmu-lens", ["meaning"], "2019年12月5日文章“名场面”小节以印象深刻的片段和经典画面释义；不作为某条站内弹幕。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "ITmedia在2001年11月1日更新的日文报道用“名場面”指动画选段。2012年8月14日4Gamer日文稿及8月15日巴哈姆特授权刊载的中文稿，都在同一动画还原图注中使用“名場面”。标2018年10月16日投稿的B站动画合集现题和简介都用“名场面”；页面标2019年7月29日的站内游戏剧情专栏现文另用它称电影《美人鱼》的一段情节。2019年12月4日IT之家确认它入选B站年度十大弹幕热词，12月5日Lens解释它可指让人记忆深刻的经典画面。")
        self.assertEqual(self.entry["meaning"], "观众一看就记得、会拿出来回味或反复引用的经典片段。可用来赞叹某个表演或画面，也可把好笑、出人意料的桥段戏称为“名场面”。")
        self.assertEqual(self.entry["notes"], "中日两版是同一报道可对照的文字，中文早期转用仍需更多材料。站内稿件保留现题、现简介与独立发布日期，专栏是作者现文。2019年榜单记录入选，“AWSL”的榜首和发送次数不属于“名场面”。")
        self.assertEqual(self.entry["aliases"], ["名場面"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-famous-scene", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-famous-scene" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class GeyouReclineEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-geyou-recline")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-geyou-sohu-anniversary", "https://tv.sohu.com/s2013/wawj20/", "full",
             "剧集回顾专题的客串表把葛优列于《我爱我家》第17、18集《不速之客》。",
             "此专题用于核对节目、演员与集名；不给这两集的首播日、镜头位置或表情包的创作日期。",
             ["origin"], "作为剧集客串的文字定位，不使用该专题视频与照片。"),
            ("mid-src-geyou-cq-ifeng-2016", "https://news.ifeng.com/c/7fcQ1mrRnfY", "full",
             "凤凰网页面标2016年7月6日，转载华龙网同日发稿；正文将《我爱我家》葛优饰演的纪春生与正在流传的沙发表情包联系，并说明聊天中用以表达疲累等。",
             "这条报道已确切书写词语；不据此定为第一个帖子，不引用配图、剧中故事高潮或健康推断。",
             ["origin", "meaning", "date"], "带有明确题名和日期的早期报刊文字，早于12月回顾所列7月25日。"),
            ("mid-src-geyou-newrank-2016", "https://www.newrank.cn/article/detail/2067", "full",
             "2016年7月6日新榜文章同时写“葛优躺”“葛优瘫”，并报告其微信监测样本中最近一周有196篇文章提到“葛优躺”，统计截点为7月6日中午。",
             "数字按该文的微信样本及文章计数口径采用，不是人数、全网频次或B站弹幕；标题里的‘千万个’不是统计结果。",
             ["meaning", "date"], "两种词形及其早期传播在同篇现文直接可核。"),
            ("mid-src-geyou-yaowen-2016", "https://m.thepaper.cn/newsDetail_forward_1580156", "full",
             "2016年12月14日同期报道列“葛优躺”入选《咬文嚼字》年度十大流行语；释例把沙发放松姿势与《我爱我家》相联，并称7月25日有一组表情包出现。",
             "保留入选和释义；7月25日不能当词语首次记录，早于这天的同期报道已经使用完整称呼。",
             ["meaning", "date"], "这是杂志评选，不是商务印书馆“汉语盘点”的名单。"),
            ("mid-src-hanyp-annual2016-net-cp", "https://www.cp.com.cn/Content/2016/12-20/1635083233.html", "full",
             "商务印书馆2016年12月20日发布的揭晓报道把“葛优躺”列在当年十大网络用语中。同一揭晓报道把“蓝瘦香菇”列入十大网络用语，把“洪荒之力”同时列入十大新词语和十大网络用语。同页将“小目标”列为年度国内词，将“定个小目标”列为年度十大网络用语。",
             "“葛优躺”：只用所属榜类、词形及揭晓日期；与年度十大流行语、新词语、杂志评选不同，不确立出处。“蓝瘦香菇”和“洪荒之力”分别按原页所列的榜类登记；揭晓日期不确定任何词形的首用。对“小目标”及“定个小目标”只取不同榜类中的入选和实际用字。",
             ["date"], "另一个独立的公布节点，明确收录的是“葛优躺”。"),
            ("mid-src-geyou-cnr-2018", "https://news.cnr.cn/native/gd/20180224/t20180224_524142157.shtml", "full",
             "央广网2018年2月24日转载报道记2016年7月25日一则艺龙商业微博使用“葛优躺”文字和相关剧照，并载个案裁判结果。",
             "这里只取报道记载的具体帖日期和对象，不当成首张表情包，也不把这篇个案报道写成对其他使用的授权或法律定性。",
             ["date"], "商业帖有具体语境，与夏初表情包开始流行分开。"),
            ("mid-src-geyou-bili-2021", "https://www.bilibili.com/opus/540833225495881291", "full",
             "B站专栏页面标2021年6月27日，现正文用“葛优躺”比喻另一位演出者在节目中表现出的放松姿势。",
             "只记用语与它在作者叙述中的对比；不引用人物其他资料、配图、节目台词或站内弹幕。",
             ["meaning", "platform_usage"], "站内作者把完整词形用作姿态类比，不推断B站首发或首轮传播。"),
            ("mid-src-geyou-wenhui-cnr-2016", "https://ent.cnr.cn/ylzt/wypl/gd/20160722/t20160722_522757906.shtml", "full",
             "央广网2016年7月22日刊载《文汇报》文章，正文把“葛优躺”指向《我爱我家》第18集《不速之客（下）》中葛优饰演纪春生的剧照姿势。",
             "采用同期文字对角色和集数的定位；刊日属于网络用法报道，原剧首播与首张表情包各需独立资料。",
             ["origin", "meaning", "date"], "第17、18集是客串范围；这篇报道具体把剧照姿势定位到第18集。"),
            ("mid-src-geyou-bili-description-2016", "https://www.bilibili.com/video/av5145971/", "metadata",
             "标2016年6月30日投稿的《御剑红尘》游戏印象曲，现简介用“葛优躺沙发.jpg”自嘲。",
             "采用题名、现简介和页面标示的投稿日；投稿日不确定简介写入时刻，不采用音视频、配图和弹幕。",
             ["meaning"], "歌曲稿件现简介的文字用法，与电视剧镜头和对应投稿日分别记载。"),
            ("mid-src-geyou-sina-gala-2019", "https://ent.sina.com.cn/tv/zy/2019-02-05/doc-ihqfskcp3139115.shtml", "full",
             "新浪娱乐2019年2月5日报道，葛优在央视春晚小品《“儿子”来了》中配合剧情重现“葛优躺”。",
             "采用报道正文所述舞台重演及刊日，与情景喜剧原集、网络表情创作和舞台具体时码分开，不采后台照片或演出音像。",
             ["meaning", "date"], "春晚小品中的同一姿势是重演。"),
        )
        shared = (
            ("mid-src-2016", ["meaning", "date"], "12月30日新华网转载的《北京日报》年末回顾以“葛优瘫”为节名，解释它与夏季社交表情的联系；不据这段判定唯一传播源。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "搜狐视频二十周年专题将葛优客串列在《我爱我家》第17、18集《不速之客》。2016年7月22日央广网刊载的《文汇报》正文具体指第18集《不速之客（下）》中纪春生的剧照姿势。标同年6月30日投稿的B站游戏印象曲现简介用“葛优躺沙发.jpg”自嘲。7月6日凤凰网所载华龙网报道和新榜文章分别记下聊天表情用法及微信样本。12月14日《咬文嚼字》十大流行语和12月20日“汉语盘点”十大网络用语均收录“葛优躺”。2019年2月5日新浪娱乐记葛优在春晚小品《“儿子”来了》中重演该姿势。页面标注2021年6月27日的B站专栏现文把另一种放松姿势比作葛优躺。")
        self.assertEqual(self.entry["meaning"], "借葛优在《我爱我家》中演出的沙发瘫坐姿态，调侃放松、疲惫或懒得动的状态。既可形容类似坐姿，也可作表情包标签自嘲。")
        self.assertEqual(self.entry["notes"], "客串集数、报道指认的剧照姿势与春晚重演是三件事。2016年只记录表情传播和用例；7月6日同期报道已有完整词形，法院报道所记7月25日只对应一则商业微博。")
        self.assertEqual(self.entry["aliases"], ["葛优瘫"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-geyou-recline", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-geyou-recline" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [] )

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class RainMelonEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-rain-melon")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-rain-melon-bili-series", "https://www.bilibili.com/bangumi/media/md22701724/", "metadata",
             "B站剧集资料列《巴啦啦小魔仙》于2008年4月12日开播、全52集。",
             "只采资料页对剧集名称和开播的记载，不将节目开播等同于此站上架，页面并未给出所指台词及其时码。",
             ["date"], "提供作品目录背景，不作为谐写出现年份。"),
            ("mid-src-rain-melon-bili-edit-2019", "https://www.bilibili.com/video/BV1J4411E7C9/", "metadata",
             "B站稿件页面标2019年5月19日投稿，所见题名用游乐标记该口音系列，所见简介提到剪辑及可能的既有相似素材。",
             "题名和简介是稿件页元数据，不见完整词形，不能据作准确台词或发言时间、首次创作或单条弹幕。",
             ["date"], "以题名定位采访报道所谈剪辑；不以浏览量或显示昵称确认历史作者标识。"),
            ("mid-src-rain-melon-ciwei-2019", "https://www.36kr.com/p/1723829452801", "full",
             "36氪授权刊载的2019年6月11日报道采访剪辑者吴木木-，记其5月4日上传自己的首个该剧口音剪辑，后有其他创作者制作相似内容。",
             "5月4日是报道记述的个人首支系列剪辑，不确立该词在其中出现或首创；标题给人的第一人印象不作词源裁决。",
             ["meaning", "date"], "被采访者的剪辑经历和报道所记传播，不等同于另一位作者的游乐剪辑。"),
            ("mid-src-rain-melon-cyol-2019", "https://zqb.cyol.com/html/2019-06/18/nw.D110000zgqnb_20190618_1-08.htm", "full",
             "2019年6月18日第08版正文并写“雨女无瓜”和“与你无关”，采访游乐口音剪辑者，并写到同题剪辑在微博被转发。",
             "只采与词义、系列题名和跨平台传播有关的报道；不据被转述的文字确认微博原帖、最早上传、台词逐字原音或具体原集。",
             ["meaning", "date"], "同期采访补足剪辑传播和俏皮拒答用法，不把不同剪辑者合并。"),
            ("mid-src-hanyp-annual2019-cp", "https://www.cp.com.cn/Content/2019/12-20/1605321564.html", "full",
             "商务印书馆2019年12月20日的揭晓报道将“是个狼人”列在12月2日发布的年度十大网络用语，并与另行发布的年度十大流行语、十大新词语分列。同一份名单也收录“雨女无瓜”。",
             "12月20日是揭晓报道的日期；12月2日是相应名单的发布日期，不是词语首用日、B站年度榜或站内发送量。",
             ["date"], "主办方揭晓页在12月2日公布的全国年度十大网络用语中列出完整词形。"),
            ("mid-src-rain-melon-ifanr-recap", "https://www.ifanr.com/1313813", "full",
             "爱范儿回顾将2019年5月4日的个人首支口音剪辑定位为占星魔仙与魔仙女王，游乐王子在之后的系列剪辑中出现。",
             "采用回顾文章所述的剪辑对象和归属日期；不据这篇报道核对稿件音轨、第一条写法或站内首传。",
             ["date"], "报道所述的5月4日只对应另一支剪辑，不是“雨女无瓜”的可核投稿日。"),
        )
        shared = (
            ("mid-src-acg19", ["platform_usage"], "标2020年1月10日的专栏现文有“雨女无瓜”小标题及相关谐写；该节将普通话原式写作“无你无关”，以《中国青年报》等现文佐定义，不采其误写为原台词。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "B站剧集资料标《巴啦啦小魔仙》2008年4月12日开播。2019年6月11日刺猬公社采访一位剪辑者，报道他5月4日上传自己的首个口音剪辑；爱范儿回顾写明该稿涉及占星魔仙和魔仙女王，游乐王子是后续剪辑对象。B站另一个以游乐为题的口音合集页面标5月19日投稿，6月18日《中国青年报》采访该题名的剪辑者并报道微博转载，说明笑写对应“与你无关”。商务印书馆2019年12月20日的揭晓报道记载，该词列入12月2日发布的全国年度十大网络用语。标2020年1月10日的B站专栏现文另用这四字作为一节标题。")
        self.assertEqual(self.entry["meaning"], "把“与你无关”按《巴啦啦小魔仙》游乐王子的发音写成“雨女无瓜”。常用来俏皮地表示和对方没关系，也能单独用来接梗。")
        self.assertEqual(self.entry["notes"], "剧集开播、不同人物的剪辑、稿件元数据与年度入选分别记录。站内专栏的小标题是现文用例，普通话形式“与你无关”据《中国青年报》；原音、台词时码和第一条写法仍待核。")
        self.assertEqual(self.entry["aliases"], ["与你无关"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-rain-melon", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-rain-melon" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class RichPowerEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-rich-power")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-rich-power-tvb-program", "https://tvbanywherena.com/series/1573-Every-Move-You-Make", "metadata",
             "TVB北美官方节目资料把《讀心神探》标2010年、共20集；可定位第17集。",
             "仅采目录剧名、年份和集数；没有用节目列表核对原播日期、普通话字幕、原片台词或站内传播时间。",
             ["date"], "官方目录只提供影视材料的基本时间与集次。"),
            ("mid-src-rich-power-mnw-2017", "https://www.mnw.cn/keji/internet/1833576.html", "full",
             "闽南网转载页标2017年9月8日，标题和正文使用完整词形；正文将表情包联系到《读心神探》第17集并举自嘲用法。",
             "只取刊日和相关释义，不用未定位的微博截图证明首帖，不采用旁例与附图，也不把报道整理写法当原片逐字字幕。",
             ["meaning", "date"], "能确证2017年媒体正文已有“可以”词形，早于2018年广传的报道。"),
            ("mid-src-rich-power-handtalk-2018", "https://www.sohu.com/a/225733905_398212", "full",
             "2018年3月16日刊文标题用“是真的可以”的写法；正文把改图与《读心神探》关联，并介绍可替换文字的在线表情工具。",
             "这是在同期写的改图和工具介绍，不是开发者原发布、实际首创或2010年字幕记录；不采用文中动图。",
             ["meaning", "date"], "为表情模板再传播及当时另一种普通话写法提供例证。"),
            ("mid-src-rich-power-hk01-2018", "https://www.hk01.com/%E5%8D%B3%E6%99%82%E5%A8%9B%E6%A8%82/212854/%E6%9C%89%E9%8C%A2%E7%9C%9F%E4%BF%82%E7%82%BA%E6%89%80%E6%AC%B2%E7%82%BA-%E9%84%AD%E5%AD%90%E8%AA%A08%E5%B9%B4%E5%89%8D%E8%88%8A%E4%BD%9C%E7%AA%81%E7%88%86%E7%B4%85-%E5%9C%8B%E5%85%A7%E6%89%8B%E9%81%8A%E9%82%80%E6%8B%8D%E5%BB%A3%E5%91%8A", "full",
             "页面标2018年7月21日刊出、2025年2月12日更新；现正文把粤语“有錢真係大晒”归于第17集，另把“有錢是真的能為所欲為的”写作截图配文，并登演员对网络流传的回忆。",
             "粤语归属和普通话图中文字为记者现文的区分；未核剧本、首发字幕或截图日期。受访者的回忆不当成原片转写。",
             ["meaning", "origin"], "采访与报道文字提供两种语体的区分，不把图片捆入登记。"),
            ("mid-src-rich-power-bili-2021", "https://www.bilibili.com/opus/516377089004494354", "full",
             "B站专栏页面标2021年4月22日，现文题名和正文用完整词形给有钱类表情包作标记。",
             "只使用站内作者写的题名和紧随的正文标签；不将所附图片当作文字原件，不收录图片，不作原剧片段、首传、字幕或弹幕记录。",
             ["meaning", "platform_usage"], "站内明确用完整词形标记表情包的作者文字。"),
            ("mid-src-rich-power-tvb-recall-2025", "https://www.tvb.com/artiste-news-c/%E9%84%AD%E5%AD%90%E8%AA%A0%E8%A2%AB%E5%81%B6%E9%81%87%E7%A7%81%E4%B8%8B%E4%BA%BA%E5%93%81%E6%9B%9D%E5%85%89-%E9%9C%B8%E6%B0%A3%E6%8B%8B%E9%87%91%E5%8F%A5-%E6%9C%89%E9%8C%A2%E7%9C%9F%E4%BF%82%E5%A4%A7%E6%99%92-%E7%B6%B2%E6%B0%91%E9%8C%AF%E9%87%8D%E9%BB%9E%E5%91%A2%E6%A8%A3%E5%98%A2-1009784", "full",
             "TVB页面标2025年11月4日发布、12月11日更新；现节目相关报道把“有錢真係大晒”联系至《讀心神探》的表情包卡牌。",
             "所见为剧方站点的现代回顾，不当成2010年原片、台词时刻、原字幕出处或普通话改图首发。",
             ["origin"], "补充粤语短式与剧集关联，不采用文章中其余个人信息。"),
        )
        shared = (
            ("mid-src-xiang", ["date"], "旧摘要把这套表情模板与真香、不打工并列，支持2018年传播背景，不作为站内用法或原片来源。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "TVB北美节目目录把《读心神探》列作2010年剧集，并列第17集。2017年9月8日闽南网所载文章已用完整普通话词形作题，并把表情包联系到该剧第17集。2018年3月16日手谈姬刊文以另一普通话写法介绍改图工具；香港01页面标2018年7月21日刊出，现文分列第17集的粤语短句和普通话截图配文，并刊出演员访谈。标2021年4月22日的B站专栏现正文仍用完整词形标示表情包；TVB标2025年11月4日发布的现文再将“有錢真係大晒”联系到该剧。")
        self.assertEqual(self.entry["meaning"], "借港剧画面和改图里的夸张口吻，调侃有钱带来的行动空间，或反过来拿自己的预算有限开玩笑。常见说法有“可以”和“是真的能”等版本。")
        self.assertEqual(self.entry["notes"], "2010年是该剧目录年份。香港01分别记录第17集粤语引句、普通话截图配文和演员对走红的回忆；TVB现文印证粤语短式与剧集的联系。普通话配文、最初改图及B站首传各有独立的时间问题。")
        self.assertEqual(self.entry["aliases"], ["有钱可以为所欲为","有钱是真的能为所欲为的"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-rich-power", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-rich-power" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class TeachingMeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-teaching-me")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-teaching-me-litv-film", "https://www.litv.tv/movie/watch/VOD00396990", "metadata",
             "LiTV粤语电影页列《逃學威龍2(粵)》的影片年份为1992，并在剧情简介把曹达华与演员吴孟达对应。",
             "只登记粤语版本的电影资料与剧情摘要，不把电影年份当作流行语年份，也未据目录核定电影原声、各国字幕或台词时码。",
             ["date"], "用于确认作品版本及角色演员，不用于转录。"),
            ("mid-src-teaching-me-bili-cut-2020", "https://www.bilibili.com/video/BV13J411n7Cb/", "metadata",
             "公开索引所见B站稿件标2020年1月12日投稿，题名同时出现带‘啊’的反问和曹达华，简介也用角色名。",
             "只采索引稿件元数据，不以投稿时间替代标题写入时间，也不作为电影对白或站内弹幕原件。",
             ["meaning", "date"], "索引所见词形附角色名，作为早期题名线索。"),
            ("mid-src-teaching-me-acfun-2020", "https://m.acfun.cn/v/?ac=16472036", "metadata",
             "AcFun稿件页标2020年6月27日，所见题名把“你在教我做事啊?”与电影简称和曹达华联系起来。",
             "此为稿件页标题、日期与角色关联，不能证明影片原声的具体写法或标题起草、词语首用日期。",
             ["meaning", "date"], "提供另一平台的同期稿件元数据，不是B站弹幕。"),
            ("mid-src-teaching-me-bili-creator-class", "https://activity.hdslb.com/blackboard/static/20220506/c74857cd3d199e15a1fbada58d8a9a44/zRr8btE8r9.pdf#page=13", "full",
             "B站《UP主成长课堂》教材PDF第13页评论区示例截图中，显示标2020年8月3日的一条回复写有“你在教我做事”。",
             "日期是图中那条回复的显示日期，不是文件出版日、B站视频弹幕或数据库原始时间戳；仅登记目标短语、日期与页面定位。",
             ["platform_usage", "meaning", "date"], "教材留存评论区例子，不据截图确认原帖地址或评论者身份。"),
            ("mid-src-teaching-me-apple-film-versions", "https://tv.apple.com/hk/movie/%E9%80%83%E5%AD%B8%E5%A8%81%E9%BE%8D-2/umc.cmc.5pdr670o455r4j2c4j0o14xg4", "metadata",
             "发行目录将影片标为1992年，演员表列吴孟达饰曹达华，音讯栏列可选的广东话（AAC）和国语（AAC）。",
             "采用发行目录所列的年份、角色和音讯语言；各版本逐字对白、台词时码和首次文字转用日期不由目录确定。",
             ["date"], "发行目录列广东话（AAC）和国语（AAC）两项可选音讯；电影年份与反问首次使用分开。"),
            ("mid-src-teaching-me-bili-esports-parody-2020", "https://www.bilibili.com/opus/422238943541614591", "full",
             "B站专栏页面标2020年8月11日，作者在自写的游戏人物戏仿段落里用“你在教我做事？”写角色反问。",
             "采用作者写出的戏仿用语与页面标示日期；虚构段落并非实际主播话语、比赛或人事记录，也非影视逐字台词或原始弹幕。",
             ["platform_usage", "meaning"], "站内电竞戏仿的作者现文，和现实主播话语及电影角色区分。"),
        )
        shared = (
            ("mid-src-game20", ["meaning", "date"], "2020年12月9日游戏盘点第一项将它与曹达华及《逃学威龙2》联系，并转述王者荣耀主播夫赖的常用说法；不把同节的粉丝玩笑当经历或实录。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "LiTV粤语页和Apple TV香港发行目录将《逃学威龙2》列为1992年电影，吴孟达饰曹达华；后者的音讯选项为广东话（AAC）和国语（AAC）。标2020年1月12日投稿的B站索引标题和6月27日标日的AcFun稿件现题都把完整反问和该角色放在一起。B站《UP主成长课堂》公开教材第13页保留一条截图中标2020年8月3日的评论区用例。页面标注2020年8月11日的B站作者专栏在虚构电竞段落中用同一句反问。12月9日17173游戏盘点将反问联系到《逃学威龙2》，并另转述《王者荣耀》主播的用法。")
        self.assertEqual(self.entry["meaning"], "用反问摆出不接受指教的姿态。既能认真表示不满，也可模仿影视角色的气势来开玩笑，特别是反讽自己明明理亏却嘴硬。")
        self.assertEqual(self.entry["notes"], "发行目录说明作品、角色和音讯，剪辑题名只反映用语转引。教材保存评论区示例，专栏是作者戏仿，年度盘点是文字转述；相应版本的原片逐字句、主播原直播与B站初传日期仍待核。")
        self.assertEqual(self.entry["aliases"], ["你在教我做事","你在教我做事啊","你在教我做事啊？"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-teaching-me", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-teaching-me" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class EdgeObEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-edge-ob")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-edge-mnw-feb-2017", "https://m.mnw.cn/keji/internet/1584530.html", "full",
             "2017年2月13日闽南网综合稿把边缘ob与大司马教人玩螳螂、在团战中等机会相联，并另用‘看着就好’释这一说法。",
             "这是同期报道对游戏语境和后续用法的解释，不是大司马首播或独创所有观战玩法的证据。",
             ["meaning", "date"], "同期报道连接《英雄联盟》团战观察和日常“先看着”的含义，不据此断定直播首用。"),
            ("extra-src-edge-bili-replay-2017", "https://www.bilibili.com/video/av10439281/", "metadata",
             "稿件页面标2017年5月9日投稿，现分P列表第3项在谈阵型和距离时用“边缘OB”。",
             "只采稿件页和分P现题文字，不把视频投稿时刻作为分P题名写入日期、主播原话、直播原片或弹幕时间。",
             ["meaning", "platform_usage"], "站内早期稿件的对战语境只按元数据登记。"),
            ("extra-src-edge-hdu-2017", "https://www.sohu.com/a/161226411_467445", "full",
             "2017年7月31日页面上，校学生会账号刊发的院系组织介绍用“边缘OB法”作题名提示，正文介绍工作与校园活动。",
             "采用当日校园文章题名和正文主题，正文未另下释义；不采成员姓名、照片或其他信息，不把标题当赛事术语解说。",
             ["meaning", "date"], "提供早期游戏以外标题用法，正文属于校园组织介绍。"),
            ("extra-src-edge-bili-vlog-2018", "https://www.bilibili.com/video/BV1as411N7C2/", "metadata",
             "标2018年7月26日投稿的漫展稿，现简介由拍摄者用“边缘OB”描述抢不到机位、只能从旁看的处境。",
             "使用现简介及独立投稿日期，不定简介写入日，不确认现场音画、剪辑或任何发送弹幕。",
             ["meaning", "platform_usage"], "有实际非游戏的站内自述，但限当前稿件文字。"),
            ("extra-src-edge-sohu-show-2019", "https://m.sohu.com/a/296495174_120099906", "full",
             "2019年2月3日的综艺回顾称大司马没有首发，并称他把这一安排说成自己的“边缘OB”。",
             "这里只取报道所述的场外候场借用，未采用综艺影像、逐字原音或节目首播日期。",
             ["meaning", "date"], "是把团战说法用于节目候场的报道，不是游戏打法指引。"),
            ("extra-src-edge-bili-king-2023", "https://www.bilibili.com/opus/837772081627136051", "full",
             "页面标编辑于2023年9月5日，站内专栏作者现正文用“边缘OB摆烂”批评在《王者荣耀》团战中从旁围观的行为。",
             "只采作者正文中的竞技游戏用语和页面编辑标记；标记不确定词句写入时间，正文不作实际对局记录或官方赛季机制说明。",
             ["meaning", "platform_usage"], "站内专栏给出另一款竞技游戏团战中的作者现文用例。"),
        )
        shared = (
            ("extra-src-dasima-ithome", ["meaning"], "2019年报道把该用语列为大司马的经典套路之一，未给具体释义或最早发言时间。"),
            ("extra-src-dasima-industry", ["meaning"], "既有行业回顾摘要将‘边缘OB’与其他游戏说法并列，概述跨游戏圈传播；不用作某一场直播或评论的原始定位。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2017年2月13日闽南网综合稿把“边缘ob”联系到大司马的《英雄联盟》团战讲解，也用它表示先看着。标5月9日投稿的B站游戏稿现分段标题使用该词；7月31日杭州电子科技大学学生会把“边缘OB法”写入校园介绍的题名。标2018年7月26日投稿的站内漫展稿现简介用它自述从旁观察。2019年2月搜狐号综艺回顾又把说法借给未首发的候场情境；编辑标记为2023年9月5日的B站专栏现文用它批评《王者荣耀》团战时从旁围观。")
        self.assertEqual(self.entry["meaning"], "游戏里指先在团战边缘观察双方状态、等合适时机再进场。挪到日常语境，也指先在旁边看看、不急着参与。")
        self.assertEqual(self.entry["notes"], "团战观察、校园题名、漫展自述和综艺候场是不同用法。B站分段现题、简介和作者正文各只登记所见文字；稿件投稿日和专栏编辑标记均不是词句写入、直播首用或弹幕发送日期。")
        self.assertEqual(self.entry["aliases"], ["边缘ob法","边缘OB大法"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-edge-ob", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "extra-edge-ob" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class SquareJungleEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-square-jungle")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-square-ninegame-jan2017", "https://www.9game.cn/news/1495801.html", "full",
             "九游页面标2017年1月9日发布，来源为Hao76游戏；题名写“正方形打野”，正文并列“正方形刷野”和“马氏入侵”，并用双方四片野区解释其几何称呼。",
             "这是同期书面释义与用例；正文中的夸张胜率、研发耗时和未定位的弹幕泛称不作事实依据。",
             ["meaning", "date"], "同篇同期游戏稿同时见到三种称呼，报页日期不是创制日期。"),
            ("extra-src-square-bili-tag-jan2017", "https://www.bilibili.com/video/av8122204/", "metadata",
             "B站稿件页标2017年1月20日投稿，现标签和视频选集第3项标题均有“正方形打野”。",
             "采用现标签、分段现题和独立投稿日期；日期不用于确定标签或分段题名的写入、直播原话、音画或弹幕时间。",
             ["platform_usage"], "站内现标签和分段题名可见完整词形，稿件主标题与直播原话不作同一层证据。"),
            ("extra-src-square-17173-qa2017", "https://lol.17173.com/news/02242017/151545563.shtml", "full",
             "2017年2月24日刊载的文字整理自述取自前一日直播；第12问以“正方形打野”询问大司马对战术教学获媒体报道的感受。",
             "作者整理的是直播问答；不是17173记者的现场访问或直播逐字原稿，问题的措辞也不确定术语的创造者和首播日期。",
             ["date"], "精确词形在提问文本里；答复未给名称起源或推广平台。"),
            ("extra-src-square-wanplus-show2019", "https://wanplus.cn/article/193906.html", "full",
             "2019年1月17日玩加电竞页面转载标注‘官方赛事中心’的预告，称节目中的两人原计划在线下打野任务执行正方形打野。",
             "这是节目预告正文的迁用，不是节目实际播出、游戏原直播、预演实况或某段对话的记录。",
             ["meaning", "date"], "文字预告把地图打法的称呼借给节目线下任务。"),
        )
        shared = (
            ("extra-src-square-17173", ["meaning", "date"], "4月10日发布的转载稿分开说明地图比喻、具体打法及经济收益；仅按当时版本的解释登记。"),
            ("extra-src-dasima-ithome", ["meaning"], "2019年回顾把它和回首掏、边缘OB并列为大司马经典说法；直播出处那一句说的是回首掏。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2017年1月9日九游刊载的Hao76游戏稿以“正方形打野”作题名，正文并列“正方形刷野”和“马氏入侵”。标1月20日投稿的B站录像合集现标签与第3段现题使用完整词形。2月24日17173刊载的直播问答整理用该词提问；4月10日转载的特玩LOL攻略说明双方四片野区与正方形的比喻。2019年1月玩加电竞刊载的赛事中心节目预告又把这叫法用在线下任务。")
        self.assertEqual(self.entry["meaning"], "《英雄联盟》中大司马讲解的一种打野思路：把双方四片野区比作四角，视对方打野动向取用野区资源。正方形是理解资源路线的比喻，这个称呼也被借来写线下仿照游戏的任务。")
        self.assertEqual(self.entry["notes"], "同期攻略给出称呼和地图比喻，问答整理与综艺预告各有自己的文字语境。B站现标签和分段现题只证稿件当前用语；原直播、文字写入及站内传播起点仍缺直接材料。")
        self.assertEqual(self.entry["aliases"], ["正方形刷野","马氏入侵"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-square-jungle", "partial", ["origin", "platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "extra-square-jungle" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class CabinetEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-cabinet")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-cabinet-sohu-2019", "https://www.sohu.com/a/316722406_120099892", "full",
             "搜狐号页面标2019年5月27日，恐怖游戏一节的标题写“我不玩了！我柜子动了！”，正文把该说法联系到主播茄子表示不再继续玩。",
             "以文章正文和段落题名见证当时已有这种语序及恐怖游戏语境；不是首播原件、真实室内情况或准确的原话顺序。",
             ["meaning", "date"], "同期游戏文章段落题名保留先说不玩、再提柜子的语序。"),
            ("mid-src-cabinet-tencent-2019", "https://cloud.tencent.com/developer/news/509253", "full",
             "腾讯云转载页面标2019年10月22日，署源为企鹅号掌游宝；介绍CS:GO圈用语时把“我柜子动了，我不玩了”列入“茄语”。",
             "只采文章列举及转载页标日；并未定位直播片段、游戏名、具体发言日或B站传播数据。",
             ["meaning", "date"], "明确呈现先说柜子、再说不玩的写法；是同期书面记录。"),
            ("mid-src-cabinet-bili-animation-2022", "https://www.bilibili.com/list/ml1577322043?bvid=BV1ce4y1d7zm&oid=555958293", "metadata",
             "B站收藏夹所选动画稿件的公开元数据标2022年7月15日投稿，作者现题将先说柜子、再说不玩的连写式放在“BOSS：”之后。",
             "只采收藏夹所选稿件的现题与页面所标投稿日期；题名转用不是原直播、动画逐字音轨、题名写入时间或弹幕发送记录。",
             ["meaning", "platform_usage"], "收藏夹所选动画稿件的公开元数据给出作者现题的连写转用，稿件日期与直播原话分开。"),
        )
        shared = (
            ("mid-src-game20", ["meaning", "date"], "2020年12月9日17173盘点把完整句与主播玩恐怖游戏相联系；这里只采表达与游戏情境，不采对个人状态的推测。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2019年5月27日标日的搜狐号文章在主播茄子的恐怖游戏段落写“我不玩了！我柜子动了！”。同年10月22日标日的腾讯云转载稿把相反语序列入“茄语”，2020年12月9日17173游戏盘点也用先说柜子、再说不玩的写法。B站收藏夹所选动画稿件标2022年7月15日投稿，其现题把同一语序的连写式写成BOSS的反应。")
        self.assertEqual(self.entry["meaning"], "借恐怖游戏主播的反应说自己被吓到了，拿身边的柜子之类的东西作借口，夸张地表示不玩或不看了。两半的顺序可以换，也可只说“我柜子动了”。")
        self.assertEqual(self.entry["notes"], "同期文字转述留有两种语序，B站动画现题另提供一次转用。标题和投稿日期分别登记；原直播发言的顺序、动画音轨与站内最早用例仍需直接材料。")
        self.assertEqual(self.entry["aliases"], ["柜子动了","我柜子动了","我不玩了，我柜子动了"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-cabinet", "partial", ["origin", "platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-cabinet" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class CrackedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-cracked")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-cracked-962-2019", "https://www.962.net/patch/411182.html", "full",
             "2019年9月17日标更新的介绍正文使用“我裂开了”，用心态崩了来解释，并把这一说法的走红与PDD联系。",
             "仅取当日标记和现有介绍文字，不采表情包及其下载文件，不把推广文字当作直播逐字稿、首用或表情包原图制作日。",
             ["meaning", "date"], "用语已进入游戏圈表情包介绍，日期来自该页的更新标记。"),
            ("mid-src-cracked-bili-gala-2019", "https://www.bilibili.com/video/av81134323/", "metadata",
             "稿件页面标2019年12月29日投稿；作者现题用“我裂开了”写看到跨年晚会节目单的反应。",
             "使用现题和独立的稿件投稿日期，不定位标题写入时刻、视频原声、弹幕或直播源头。",
             ["meaning", "platform_usage"], "完整词形在当前稿件题名中，其语境是对节目单感到意外。"),
            ("mid-src-cracked-douyu-2019", "https://m.sohu.com/a/367003351_120099888", "full",
             "2020年1月15日的报道把“我裂开了”和GKD列在斗鱼2019十大弹幕的‘拔高题’，并把这句的流传与冬瓜和PDD联系起来。",
             "这是斗鱼榜单的报道，用于确认年度传播和报道归属；正文所称超过2.16亿次仅指‘666’，无本词独立计数或直播首用证明。",
             ["meaning", "date"], "斗鱼年度分类与B站活动是两套记录，不沿用排行数字。"),
            ("mid-src-cracked-bili-vup-2020", "https://www.bilibili.com/opus/411301590284304067", "full",
             "B站现文页面标编辑于2020年7月13日；回顾7月9日晚菜菜子Nanako开播时，作者以“我裂开了”记述观众惊讶。",
             "这是B站作者已公开的正文对直播观众反应的记述，不是独立取得的发送弹幕、每条时间或精确数量。",
             ["meaning", "platform_usage"], "实际站内文章写出全句，正文所指直播与页面编辑日期分开登记。"),
            ("mid-src-cracked-wechat-2020", "https://www.sohu.com/a/432759081_132336", "full",
             "新快报11月18日的报道转述腾讯微信官方账号当天宣布新增6个表情，正文列表和输入示例写“裂开”。",
             "表情名是短式“裂开”，标题的完整句不等于产品正式名称；不以公告日期确定词语初出或用户全量更新。",
             ["meaning", "date"], "写清社交工具采用的短式表情名与2020年公布日期；不收录图像。"),
        )
        shared = (
            ("mid-src-memes19", ["meaning", "date"], "新浪看点页面标2020年1月11日，文内称B站2019流行梗大赏于1月9日发布，电竞类一节解释本词。它与正文另述的2019年度弹幕单项AWSL和各自计数分开。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2019年9月17日标更新的乐游网表情包介绍已写“我裂开了”，用心态崩了释义，并把流传与PDD联系起来。标12月29日投稿的B站稿现题用它写看到跨年晚会节目单的惊讶。2020年1月，新浪看点的B站流行梗盘点收录完整词形，搜狐号关于斗鱼2019年度弹幕的报道另将它列入“拔高题”。B站活动专栏页面标编辑于2020年7月13日，现文用全句转述7月9日开播时的观众反应；同年11月18日新快报所报道的微信新增表情名是短式“裂开”。")
        self.assertEqual(self.entry["meaning"], "夸张地说自己一时承受不住，用来吐槽受挫，也可以笑着表示意外或惊讶。短式“裂开”还成为微信表情名。")
        self.assertEqual(self.entry["notes"], "节目单标题是作者的惊讶用法，站内活动专栏是对观众反应的文字转述。斗鱼报道所称超过2.16亿次仅指“666”；微信表情名是短式，而非完整句。")
        self.assertEqual(self.entry["aliases"], ["裂开"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-cracked", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-cracked" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class EncryptedDaveEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-encrypted-dave")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-encrypted-dave-chaping-2020", "https://www.thepaper.cn/newsDetail_forward_6031297", "full",
             "2020年2月17日差评文章把“歪比歪比”“歪比巴卜”写作网友对戴夫说话声的拟音，记述主播大司马借它和戴夫对话，以及B站相关二创。",
             "同日转载不另外计样本；用正文对流行写法与二创的记述，不编录个人经历、界面图或音视频，也不把音译概述写成精确官方台词或首称日期。",
             ["meaning", "date"], "同期报道区分游戏角色说话、大司马的模仿和站内再创作；这里没有游戏录音原件。"),
            ("mid-src-encrypted-dave-tuoluo-2020", "https://youxituoluo.com/524706.html", "full",
             "2020年4月8日发布的游戏陀螺文章在开篇并用“歪比歪比，歪比巴卜”，把它列为随大司马直播及网友再创作传播的表达之一。",
             "仅采文首列举；不是音频实录、首次创制论证或明确哪场直播最早出现该表述。",
             ["meaning", "date"], "呈现带逗号的连续写法，报道时间不是直播首场日期。"),
            ("mid-src-encrypted-dave-bili-recap", "https://www.bilibili.com/opus/472913458784046461", "full",
             "页面标编辑于2022年12月22日；作者回顾2020年鬼畜作品，现正文第12项在大司马条目的关键词中写“歪比巴卜”，内嵌稿件另有自己的标题。",
             "这里的第12项为作者的作品排行，标题、关键词、稿件日期和样本统计日期分开；不当作B站官方词语榜、剪辑里实际台词或弹幕发送时间。",
             ["meaning", "platform_usage"], "完整词形实际位于B站个人专栏作者的关键词中；不给稿件题名、最早使用或人数作替代证明。"),
        )
        shared = (
            ("mid-src-index20", ["date"], "2020年9月16日词单分列“大司马加密通话”和连写式“歪比歪比歪比巴卜”；属于站外词项登记，不是站内实例。"),
            ("mid-src-douyu20", ["meaning", "date"], "斗鱼页面日期2021年1月7日，2020年度榜第7项合列“歪比歪比/歪比巴卜”；正文联系戴夫拟声与主播模仿，年全站总量不是该项次数。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2020年2月17日差评在澎湃号发文，把两种写法解释为网友对戴夫说话声的拟音，并分别记述大司马在直播中模仿和B站相关二创。4月8日游戏陀螺文章并用两种短式；9月16日18183的站外词单列出连写式。2021年1月7日斗鱼发布的2020年十大弹幕将两种短式合列在第7项。B站《用鬼畜回顾2020》现文第12项的大司马条目写有“歪比巴卜”；页面标编辑于2022年12月22日。")
        self.assertEqual(self.entry["meaning"], "用汉字模仿《植物大战僵尸》角色疯狂戴夫含糊的说话声。大司马也拿它装作在和戴夫对话；后来可借来调侃明明在说话、旁人却听不懂的场面。")
        self.assertEqual(self.entry["notes"], "差评的直播和二创叙述、斗鱼榜单以及B站个人作者的关键词各自独立。2020年是回顾对象和斗鱼榜统计年度；2022年12月22日是专栏页面编辑标记。中文拟声不是可逐字校勘的游戏台词或正式译文。")
        self.assertEqual(self.entry["aliases"], ["歪比歪比","大司马加密通话","歪比歪比歪比巴卜"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-encrypted-dave", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-encrypted-dave" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class HesitationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-hesitation")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-hesitation-fromsoftware-release", "https://www.fromsoftware.jp/ww/pressrelease/20230926_sekiro_salesdata.html", "full",
             "FromSoftware 2023年9月26日公告的产品栏登记《SEKIRO: SHADOWS DIE TWICE》最初于2019年3月22日发售。",
             "只取发行记录，不用发售日回推中文原字幕、日文原音、玩家续句或其他平台的首次记录。",
             ["date"], "产品栏给发售的日级时间，不用该时间填词条起源。"),
            ("mid-src-hesitation-gamersky-intro-2019", "https://www.gamersky.com/handbook/201904/1170131.shtml", "full",
             "游民星空页面标2019年4月4日；开篇导语用“犹豫就会败北”介绍《只狼》剑圣关卡，另说明下文是B站作者分享的攻略。",
             "只采用网页导语的书面用词与页面日期；导语不归给分享攻略的UP主，也不据此核定游戏字幕、未读原稿或后半句首用。",
             ["meaning", "date"], "4月4日中文单句用例见于刊载页导语，攻略署名和文字归属分开。"),
            ("mid-src-hesitation-gamersky-pair-2019", "https://www.gamersky.com/wenku/201904/1176305.shtml", "full",
             "2019年4月23日标日的同站玩家创作合集用“犹豫就会败北 果断就会白给”作题名，正文介绍玩家新创作。",
             "证明文章题名已并列两半，未采图集、图片出处或素材音频；题名不能单独确定游戏里的完整台词或续句作者。",
             ["meaning", "date"], "4月23日题名用“果断就会白给”接在前半句后面，区别于4月4日导语的单句用法。"),
            ("mid-src-hesitation-bili-anime-2019", "https://www.bilibili.com/opus/263368489809420569", "full",
             "B站专栏页面标2019年6月10日；作者现正文将《只狼》的“犹豫就会败北”转用于文章所称《灭鬼之刃》的情节，并改写成“犹豫就会白给”。",
             "按作者的作品称谓和当前标题、正文登记跨作品用法；改写不是动画台词、游戏字幕，也不是“果断就会白给”的首次使用记录。",
             ["meaning", "platform_usage", "date"], "当作现文的跨作品改写，保留“犹豫就会白给”与常见下联的区别。"),
            ("mid-src-hesitation-bili-interactive-2019", "https://www.bilibili.com/opus/277051753106172828", "full",
             "页面标2019年7月17日，创作中心作者在介绍‘亮剑守护者’的试玩点评中写“犹豫就会败北，果断就会白给”。",
             "这是对其他互动作品的站内编辑正文，非《只狼》的原台词、该互动视频画面、字幕或弹幕记录。",
             ["meaning", "platform_usage", "date"], "创作中心的具体直读文本证明这副对句已被用于另一个作品的试玩点评。"),
            ("mid-src-hesitation-17173-annual-2019", "https://news.17173.com/content/12062019/102647204_5.shtml", "full",
             "2019年12月6日17173盘点把第一句归给角色苇名一心，把第二句解释为玩家续接，用两种尝试都会失败来调侃高难度情境。",
             "所记前半台词归属和续接关系是当年游戏文章的叙述；不是游戏原始字幕或最早一份玩家创作的确认。",
             ["origin", "meaning", "date"], "同期说明清楚区分角色用语与玩家补句，并给出成对使用时的反差意思。"),
            ("mid-src-hesitation-activision-quote", "https://blog.activision.com/sekiro/2020-10/The-Game-of-the-Year-Free-Update-is-Here", "full",
             "Activision 2020年10月28日免费更新公告把英文“Hesitation is defeat.”署为“Isshin, The Sword Saint”。",
             "同作第一方公告支持英文引句的角色归属和公告刊日；不据此确认发行日、简中或日文原字幕，以及玩家补句。",
             ["origin", "meaning"], "官方英文公告支持前半句的角色归属；公告日期不用于确认游戏发售、中文用法或续句时间。"),
            ("mid-src-hesitation-bili-paired-2023", "https://www.bilibili.com/opus/783963881168961536", "full",
             "B站专栏页面标编辑于2023年4月14日；现正文把中文“犹豫，就会败北”列为上联，把玩家反讽的“果断，就会白给”列为下联。",
             "仅登记作者现文中的中文对句和页面编辑标记；该时间不是词句写入或游戏发行日，也不以作者转述校定原游戏字幕或玩家续句首用。",
             ["meaning", "platform_usage"], "中文专栏现文把角色句与玩家反讽下联分开；编辑标记不是词句写入日期。"),
            ("mid-src-hesitation-ciweimao-achievement", "https://mip.ciweimao.com/chapter/103099555", "full",
             "章节正文把“犹豫，就会败北”和“果断，也会白给”分行对举。后者还用作小说中的成就名，触发条件是角色刚复活便受到致命伤害。",
             "成就设定属于小说情节，词形取自章节现文。",
             ["meaning"], "小说现文先把两句并排写出，又把“果断，也会白给”单独用作角色刚复活就被击倒的虚构成就名。"),
            ("mid-src-hesitation-taptap-upgrade", "https://www.taptap.cn/moment/313469942039054875", "full",
             "2022年8月29日的帖子以“犹豫就会败北，果断也会白给”开头，发帖人接着讲述耗尽强化材料后对结果的失望。",
             "页面日期对应这篇玩家帖；用例取自文字，强化过程为发帖人自述。",
             ["meaning", "date"], "标注2022年8月29日的《原神》玩家帖用“犹豫就会败北，果断也会白给”自嘲耗光强化材料的遭遇。"),
        )
        shared = (
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "FromSoftware的公告把《只狼：影逝二度》发售日登记为2019年3月22日。游民星空4月4日刊载页的导语已使用中文前半句，4月23日的玩家创作合集题名则接上“果断就会白给”。6月10日标日的B站专栏现文把《只狼》的说法改写到文章所称《灭鬼之刃》的情节；7月17日哔哩哔哩创作中心又在另一部互动作品的试玩点评用这副对句。12月6日17173盘点把前半句归给苇名一心，把后半句归为玩家续接。Activision 2020年10月28日免费更新公告将英文“Hesitation is defeat.”署为剑圣一心。页面标编辑于2023年4月14日的B站专栏现文把“果断，就会白给”列作反讽下联。另一种接法“果断也会白给”见于《咸鱼反派的自我修养》第二十九章现文和标注2022年8月29日的《原神》玩家帖。")
        self.assertEqual(self.entry["meaning"], "“犹豫就会败北”说的是迟疑会错失机会。玩家接上“果断就会白给”或“果断也会白给”，调侃自己下手倒是快，结果照样栽了。")
        self.assertEqual(self.entry["notes"], "游戏发售、英文引句公告、中文用例和题名并列各有材料；其中中文后半是玩家的反讽续句。游戏中文、日文的版本原字幕与网络首用日期仍缺直接证据。")
        self.assertEqual(self.entry["aliases"], ["果断就会白给", "犹豫就会败北，果断就会白给", "果断，也会白给", "犹豫就会败北，果断也会白给"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-hesitation", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-hesitation" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class PainMaskEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-pain-mask")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-pain-mask-17173-item2016", "https://news.17173.com/z/pvp/content/07272016/115845273.shtml", "full",
             "2016年7月27日17173署名文章介绍7月22日体验服装备调整，正文第二项用“痛苦面具”作装备名称并讨论消耗效果。",
             "只采署名原文，不以现页自动摘要代替正文；体验服及报道日期均不是装备最初上线、外号或表情梗起始日期。",
             ["meaning"], "2016年的装备专名证据；和较晚的玩家用语分开。"),
            ("mid-src-pain-mask-gamersky-2018", "https://shouyou.gamersky.com/news/201805/1042991.shtml", "full",
             "标2018年5月2日且注明来源‘官网’的活动嘉宾介绍，在拖米段直接把“痛苦面具”写作他的外号。",
             "只确认该转载介绍的署源、刊载日期与外号，不据此定位最初命名、原公告日期、个人外貌或活动实际到场。",
             ["meaning"], "早于2020年年度榜的专人昵称用法，不等于所有表情用法由此发端。"),
            ("mid-src-pain-mask-s10-sohu-2020", "https://www.sohu.com/a/426472250_120698805", "full",
             "2020年10月22日的S10文章用“痛苦面具”描述《英雄联盟》赛场上选手失利时的表情，并以该游戏装备“兰德里的折磨”作类比。",
             "当年报道可证明赛事中如何使用，不按该文的单一首发归因排除较早用法，不把《英雄联盟》的装备正式名写成‘痛苦面具’。",
             ["meaning", "date"], "存比赛语境和比喻对象；保留《王者荣耀》装备与《英雄联盟》类比的区分。"),
            ("mid-src-pain-mask-douyu-interview-2021", "https://www.sohu.com/a/462566309_515611", "full",
             "2021年4月23日标日的斗鱼平台文章交代采访及口述整理；拖米在第一人称段落中称观众曾以“痛苦面具”调侃他。",
             "只采被访者对外号用法的自述，文章日期不指代命名日期；不随文整理个人资料或其他外号。",
             ["meaning"], "与2018年嘉宾介绍中所记别称交叉，未给专人昵称的首次公开时间。"),
            ("mid-src-pain-mask-bili-replay-notes-2023", "https://www.bilibili.com/opus/779216984491425801", "full",
             "B站专栏页标2023年3月31日；标题指向3月30日的一场直播，作者现文在76:29的品尝和77:17的即兴表情附近用“痛苦面具”标记表情反应。",
             "分钟标记是作者为录像标的播放位置，不是弹幕发送、评论发表或词句写入时间；只采文字，不据此断定所链接的音画或游戏装备。",
             ["meaning", "platform_usage"], "站内作者录像导览里的表情义，以独立页面日期和录像播放位置分别登记。"),
            ("mid-src-pain-mask-whu-cp-2024", "https://xwcbpl.whu.edu.cn/d/file/p/2024/01-15/b1c32d23997153feca3684bc012775ae.pdf#page=9", "full",
             "2024年1月《新闻与传播评论》原论文的PDF第9页（印刷第64页），将“痛苦面具”列作B站情侣视频受众话语中的网络段子／梗。",
             "登记研究者对特定圈层用语的归类；该例并未对应可定位的逐条弹幕、个词词频、发送时刻或平台首用。",
             ["platform_usage"], "补充研究所记的非游戏受众语境，不把研究分类当成原始弹幕样本。"),
        )
        shared = (
            ("mid-src-douyu20", ["meaning", "date"], "斗鱼2021年1月7日刊载的2020年十大弹幕名单第5项用《王者荣耀》装备比喻表情；文首当年全站总数不属于单个用语。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2016年7月27日17173的《王者荣耀》装备分析已列“痛苦面具”。2018年游民星空刊载的开黑节介绍把它写作嘉宾拖米的外号，2021年斗鱼访问另有拖米自述。2020年10月22日的S10指南用它形容选手失利的表情，并类比《英雄联盟》的装备“兰德里的折磨”。斗鱼刊载页面标2021年1月7日，正文把它列为2020年十大弹幕第5项。标2023年3月31日的B站作者专栏在录像文字导览中用它形容品尝时的表情；2024年《新闻与传播评论》的研究另将其列为情侣视频受众使用的网络梗。")
        self.assertEqual(self.entry["meaning"], "本是《王者荣耀》的一件法术装备，也被借作给人起的外号。用“戴上痛苦面具”调侃时，说的是吃瘪、无奈或受不了而露出的夸张表情。")
        self.assertEqual(self.entry["notes"], "《王者荣耀》装备名、嘉宾拖米的外号和形容表情的说法分开。《英雄联盟》类比的是另一件装备；B站导览所记分钟是录像播放位置，不是弹幕或评论的发送时间。研究论文的圈层用语归类不对应单条弹幕或词频。")
        self.assertEqual(self.entry["aliases"], ["戴上痛苦面具"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-pain-mask", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-pain-mask" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class PrawnEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-prawn")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-prawn-qilu-youth-2017", "https://news.youth.cn/jsxw/201702/t20170207_9089821.htm", "full",
             "中国青年网2017年2月7日标发稿的齐鲁晚报文章描述“皮皮虾我们走”表情包刷屏，并以‘有一种说法’交代游戏玩家使用“源龙星，我们走”。",
             "是当时传播报道和转述；不把转述当原直播、原帖、通行句式的唯一来源或具体首创。",
             ["meaning", "date"], "可证明2月初同期报道已经使用目标无逗号形，游戏玩家段保留原文归属语气。"),
            ("mid-src-prawn-bili-cover-2017", "https://www.bilibili.com/video/av9157308/", "metadata",
             "B站翻唱推荐稿件页标2017年3月14日投稿；上传者现简介借“皮皮虾，我们走”招呼读者，并另请读者留言提建议。",
             "只采公开稿件的现简介和独立投稿日期。文字是上传者的推荐用语，不是歌曲歌词、音轨、简介写入日、弹幕或早期表情图。",
             ["meaning", "platform_usage"], "只登记音乐推荐场景里的作者现简介与稿件日期，不推定早期原弹幕。"),
            ("mid-src-hanyp-annual2017-ceremony-cp", "https://www.cp.com.cn/Content/2017/12-21/1522311263.html", "full",
             "商务印书馆12月21日刊发的“汉语盘点2017”仪式回顾称年度十大网络用语于12月19日发布，并列“皮皮虾，我们走”及未带问号的“还有这种操作”。",
             "12月21日是仪式及回顾的日期；该稿记12月19日发布，同一主办方12月19日专稿记12月18日。两篇各自登记，名单与发布日期均不作词语起源证据。",
             ["date"], "主办方12月21日仪式回顾的年度名单再次收录本词，正文另记12月19日发布，非首用。"),
        )
        shared = (
            ("mid-src-2017-publisher", ["date"], "商务印书馆12月19日专稿以完整词形收录为年度十大网络用语，正文把中心发布记在12月18日。这里仅据此登记年度入选。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "中国青年网2017年2月7日刊载的齐鲁晚报文章记录表情包传播，并把“源龙星，我们走”列作有关游戏句式的一种说法。标3月14日投稿的B站翻唱推荐稿件现简介用该句招呼读者。商务印书馆12月19日专稿与12月21日仪式回顾均把本词列入2017年度十大网络用语，两稿分别记载12月18日和12月19日发布。")
        self.assertEqual(self.entry["meaning"], "把皮皮虾当作荒诞的坐骑，像招呼伙伴一样说“我们走”。常借这句轻松转场；换成“回来”或“倒走”时，则用相同的呼唤口吻接着玩笑。")
        self.assertEqual(self.entry["notes"], "报道与榜单都显示2017年已在传播；游戏句式的来历是报道转述。B站翻唱推荐只登记作者现简介与页面所标投稿日，最早表情、原始游戏帖和早期站内正文仍缺直接材料。")
        self.assertEqual(self.entry["aliases"], ["皮皮虾我们走"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-prawn", "partial", ["origin", "platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-prawn" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class SuchOperationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-such-operation")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-such-operation-taptap-2017", "https://www.taptap.cn/moment/15223411127093550?group_id=4911", "full",
             "TapTap页面标2017年5月15日；《神迹时代》玩家在主帖报告对局疑似卡住、好像没扣分，并用“还有这种操作？”表达惊讶。",
             "仅取玩家主帖的反问、页面日期和作者所述情境；原帖没有确认故障机制，此例不是回击他人的用语或首创证据。",
             ["meaning", "date"], "确有同一形式的早期游戏原帖；首创、传播路线要另有资料。"),
            ("mid-src-such-operation-youth-2017", "https://qnzs.youth.cn/tsxq/201706/t20170629_10189016.htm", "full",
             "2017年6月29日中国青年网把“还有这种操作？！”列入上半年用语，解释游戏中既可赞扬也可吐槽出乎意料的操作，亦适合表达一般的惊讶或疑惑。",
             "这里只采用当时释义和文字形式，报道概述不是最早游戏对话、具体直播或声量统计。",
             ["meaning", "date"], "年中已有文字解释，和12月正式榜单是不同来源与不同时间。"),
            ("mid-src-such-operation-v2ex-2017", "https://www.v2ex.com/t/378534", "full",
             "V2EX公开主题的作者日期为2017年7月28日，标题里用完整反问评论在一个网站上的使用体验。",
             "用真实非游戏题名和发帖日期，不把讨论里的推测当成产品机制事实，也不采账号信息。",
             ["meaning", "date"], "站外用户直接用于网站使用体验，是当年的扩展用例。"),
            ("mid-src-such-operation-bili-model-aircraft-2017", "https://www.bilibili.com/video/av14144941/", "metadata",
             "B站航模稿件页面标2017年9月3日投稿；上传者在现题借“还有这种操作”的感叹式表达对花式表演的惊叹。",
             "只采稿件现题和页面标明的投稿日期，不据此确定标题写入、原视频发布、音画或弹幕发送日期。",
             ["meaning", "platform_usage"], "早期站内非游戏的现题转用，证据层级为稿件公开元数据。"),
            ("mid-src-such-operation-bili-comics-2018", "https://www.bilibili.com/opus/75289234806485428", "full",
             "B站页面标2018年1月19日，个人专栏作者在回顾《游戏王》漫画的情节时用“还有这种操作？”引导读者表示意外。",
             "只证当前站内作者自己写的反问；不是漫画原作台词、不用插图、也不据页面日期确认该表达首次写入或某条弹幕发送。",
             ["meaning", "platform_usage"], "漫画评论的作者现文直接使用完整反问；与B站索引仅有标题的材料分开。"),
            ("mid-src-hanyp-annual2017-ceremony-cp", "https://www.cp.com.cn/Content/2017/12-21/1522311263.html", "full",
             "商务印书馆12月21日刊发的“汉语盘点2017”仪式回顾称年度十大网络用语于12月19日发布，并列“皮皮虾，我们走”及未带问号的“还有这种操作”。",
             "12月21日是仪式及回顾的日期；该稿记12月19日发布，同一主办方12月19日专稿记12月18日。两篇各自登记，名单与发布日期均不作词语起源证据。",
             ["date"], "主办方12月21日仪式回顾同榜列不带问号的写法，正文另记12月19日发布。"),
            ("mid-src-such-operation-bili-game-tv-2019", "https://www.bilibili.com/opus/249264697681468079", "full",
             "页面标2019年5月3日；B站个人专栏作者回忆自己观看《游戏东西》附属赛事栏目时的感觉，在现正文用“还有这种操作”写自己的惊讶。",
             "采用作者自己的第一人称回忆与页面日期；这不是节目原话、其他观众当时所说的话或该词的首次使用记录。",
             ["meaning", "platform_usage"], "B站作者现文用这句话写自己的观赛惊讶，而不是节目中说出的台词。"),
        )
        shared = (
            ("mid-src-2017-publisher", ["date"], "商务印书馆12月19日专稿第7条以带问号全句收录为年度十大网络用语，正文把中心发布记在12月18日。这里仅据此登记年度入选。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2017年5月15日TapTap《神迹时代》论坛主帖已用完整反问写玩家的意外反应。6月29日中国青年网解释游戏中用它赞叹或吐槽；7月28日V2EX主题拿它评论网站使用体验；标9月3日投稿的B站航模稿现题用感叹式赞叹花式表演。商务印书馆12月19日专稿将带问号的全句列入年度十大网络用语，记中心于12月18日发布；12月21日仪式回顾也列该词，但记作12月19日发布。2018年B站个人专栏现文用完整反问评论漫画情节，标2019年5月3日的另一专栏作者在第一人称回忆中用它写自己观看游戏赛事节目时的惊讶。")
        self.assertEqual(self.entry["meaning"], "看到出乎意料的操作或处理方式时的反问。既能赞叹别人想到了妙招，也能吐槽怪招，后来也用来评论游戏之外的意外做法。")
        self.assertEqual(self.entry["notes"], "TapTap玩家主帖和B站作者回忆都是可见文字用例；回忆中的节目场面早于文章，不由文中的说法确认节目原话或该词初出。")
        self.assertEqual(self.entry["aliases"], ["还有这种操作","还有这种操作！"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-such-operation", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "mid-such-operation" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class SleepTeaEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "extra-sleep-tea")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("extra-src-sleep-tea-taptap-2019", "https://www.taptap.cn/moment/15217125698309987", "full",
             "《忍者必须死3》玩家攻略页标修改于2019年7月14日；现正文在列举虚构游戏道具时使用“昏睡红茶”作戏称。",
             "仅采用作者写出的短称和游戏语境，不把编辑日作写入或首称日期，不把玩家戏称当官方道具名、现实物品或操作做法。",
             ["meaning", "date"], "站外早期现文已有词形，直接指游戏语境中的道具。"),
            ("extra-src-sleep-tea-bili-comic-2019", "https://www.bilibili.com/opus/295545422720807455", "full",
             "B站页面标2019年9月5日；个人专栏现正文用“昏睡红茶”作比喻，写漫画《开局一条鲲》的角色突然昏倒。",
             "只采专栏作者现文里的比较；它不是漫画原对白，也不表明角色确曾饮用，不能据此确定词句写入时刻或原始弹幕。",
             ["meaning", "platform_usage", "date"], "直接站内作者短语应用，文字所指是虚构剧情的反应，不是具体操作。"),
        )
        shared = (
            ("extra-src-bili-inmu-guide", ["meaning"], "既有社区解说只用作虚构道具的文化背景，不用作原作内容、中文称谓首用或传播路线证据。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "既有B站社区解说将这个叫法与成人虚构剧情的饮品道具相联系。TapTap《忍者必须死3》玩家笔记标修改于2019年7月14日，现正文用该词戏称游戏道具。标2019年9月5日的B站专栏现文借这个词比喻漫画《开局一条鲲》的角色突然昏倒。")
        self.assertEqual(self.entry["meaning"], "在二创里借虚构作品的饮品道具指代角色昏倒，也可戏称游戏道具。此说法带有非自愿侵害的虚构背景，与现实饮品的作用无关。")
        self.assertEqual(self.entry["notes"], "两条2019年材料分别是玩家道具戏称和专栏作者比喻。TapTap的日期是页面修改标记；两页都不能确定中文称呼首用、词句写入时刻或传播路线。")
        self.assertEqual(self.entry["aliases"], ["昏睡の紅茶","昏睡紅茶"])
        result = matrix()
        queue = next(q for q in result["research_queue"] if q["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("extra-sleep-tea", "partial", ["origin"], "unknown"))
        cells = [c for c in result["cells"] if "extra-sleep-tea" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class ChickenBeautyEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-chicken-beauty")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-chicken-beauty-sina-song2016", "https://ent.sina.cn/music/yneidi/2016-12-02/detail-ifxyiayq2031396.d.html", "full",
             "2016年12月2日新浪娱乐把《只因你太美》登记为SWIN-S首张迷你专辑《New World》的第三支单曲，并报道已上线。",
             "只取同期报道中的歌曲、艺人与单曲定位；报道日期不解决不同音乐渠道首次上线日，不把歌名当空耳，也不收录歌词、音视频或封面。",
             ["meaning"], "明确原曲名称与团体署名，区别于网络空耳。"),
            ("mid-src-chicken-beauty-youth-show2018", "https://news.youth.cn/jsxw/201801/t20180119_11310161.htm", "full",
             "中国青年网2018年1月19日刊载的中国网报道写明，《偶像练习生》首期安排当天在爱奇艺上线。",
             "报道给出节目首期的排期；个人片段录制、单独上传和空耳词形各有不同的证据。",
             ["meaning"], "同期节目排期独立于个人素材和空耳流传。"),
            ("mid-src-chicken-beauty-ithome2019wrap", "https://www.ithome.com/0/468/320.htm", "full",
             "IT之家2020年1月13日报道B站2019年鬼畜区年终盘点：蔡徐坤获“最具人气素材”，“鸡你太美”与AWSL、奥利给同列站内年度弹幕梗前三。",
             "前三是报道所列的三项，未给本词的单项名次或发送量；“最具人气素材”评的是人物素材。",
             ["date"], "人物素材奖与三个年度弹幕梗是不同项目。"),
            ("mid-src-chicken-beauty-bili-essay2022", "https://www.bilibili.com/opus/710113889854947352", "full",
             "页面标2022年9月26日，个人专栏作者在现题、关键词与正文以“鸡你太美”讨论同一素材的二次创作，并在正文玩“基尼太美”的谐音。",
             "这是作者当下可读的历史回顾与谐音写法，不能把作者提出的2019年某稿件当作首发，也不采正文人物评价、流行程度或原稿内容。",
             ["meaning","platform_usage"], "完整词形是站内个人作者实写；后续谐音作为现文用法而非未经证实的词源。"),
        )
        shared = (
            ("mid-src-lawyer-letter-bili2019", ["origin","meaning","date"], "同一报道连接原歌曲、个人片段和站内二创；刊期是当时已见传播的节点。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        self.assertIn(
            "另取报道对歌曲、节目自我介绍片段及B站改编的记述；原始音轨、首发稿件和词形首用须有各自证据。",
            self.sources["mid-src-lawyer-letter-bili2019"]["limitations"],
        )

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "amplifier"))
        self.assertEqual(origin["summary"], "2016年12月2日，新浪娱乐报道SWIN-S单曲《只因你太美》上线。中国青年网2018年1月19日刊载的报道给出《偶像练习生》首期当天的上线安排。刺猬公社2019年4月17日的署名报道将“鸡你太美”空耳联系到蔡徐坤节目自我介绍片段所用歌曲，并记录它在B站二创中的传播。IT之家2020年1月13日的报道把蔡徐坤获“最具人气素材”与该词列入年度弹幕梗前三分开记载。页面标2022年9月26日的B站个人专栏在现题和正文继续用这个词，还写出“基尼太美”的谐音。")
        self.assertEqual(self.entry["meaning"], "歌曲《只因你太美》中的同名短句被听写成“鸡你太美”。这一空耳后来用于指认围绕蔡徐坤节目自我介绍片段的二次创作；它不是SWIN-S原歌曲名。")
        self.assertEqual(self.entry["notes"], "2019年是已有同期报道的传播年份。歌曲上线、节目排期、盘点刊期与专栏页标属于各自材料；空耳首见及个人片段的初次发布仍是研究缺口。")
        self.assertEqual(self.entry["aliases"], ["只因你太美空耳"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-chicken-beauty", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-chicken-beauty" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class HaozhiEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-haozhi")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-haozhi-bili-column2020", "https://www.bilibili.com/opus/456588824964631451", "full",
             "页面标2020年11月12日，作者现正文用“好自为之”与“耗子尾汁”作对照，解释鬼畜中的谐音写法。",
             "只采站内作者明写的对照，不采涉及人物生平的评价、截图、视频原音或最早投稿年的归属。",
             ["meaning","platform_usage","date"], "当年可读的平台作者用例之一；不把其写法或转述当视频原始字幕证据。"),
            ("mid-src-haozhi-netease-sample2020", "https://m.thepaper.cn/newsDetail_forward_10069980", "full",
             "网易数读2020年11月21日发表采样分析：弹幕样本中“耗子尾汁（好自为之）”和“越来越离谱”在11月初增长；在所采相关视频的标签中，“年轻人不讲武德”出现最频繁。",
             "弹幕趋势与视频标签是两种样本结论；10月28日的样本节点指另一短句，不代表本词首发。文中样本不能代替平台全量或某条弹幕的发送记录。",
             ["meaning","date"], "样本中“耗子尾汁（好自为之）”在11月初增长，所述趋势限该文抽取的B站弹幕。"),
            ("mid-src-haozhi-bili-card2020", "https://www.bilibili.com/opus/470429017768093734", "full",
             "B站页面标2020年12月19日；《魔卡幻想》个人评测现正文用“我劝对面，耗子尾汁”来调侃卡牌对手。",
             "采用个人评测里的用词；页面日期不是原弹幕发送时间，正文也不是游戏官方对白。",
             ["meaning","platform_usage","date"], "个人卡牌评测的“十一月的雨”一节用这句话来调侃游戏对手。"),
        )
        shared = (
            ("mid-src-baoguoma", ["origin","meaning","date"], "羊城晚报2020年11月27日转引自述视频时并记两种写法，并举游戏解说用“我劝你耗子尾汁”；1月5日是报道回溯。"),
            ("mid-src-words20", ["date"], "澎湃2020年12月16日的报道记录一个合句在《语言文字周报》海选呼声较高、未进入该年度正式十大。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "amplifier"))
        self.assertEqual(origin["summary"], "页面标2020年11月12日的B站专栏现文对照“好自为之”和“耗子尾汁”。11月21日，网易数读报告其B站弹幕样本中这个写法在11月初升温。11月27日，《羊城晚报》在转引马保国自拍视频时并记两种写法，并举游戏解说借用的例子。12月16日，澎湃新闻报道，含该词的合句在《语言文字周报》年度海选获支持但未入选。页面标12月19日的B站个人卡牌评测现文又把它用于游戏玩笑。")
        self.assertEqual(self.entry["meaning"], "“好自为之”的谐音写法，借原来的告诫口吻来开玩笑，可用于戏谑地劝别人或提醒自己。")
        self.assertEqual(self.entry["notes"], "2020年有多处文字和抽样传播记录。报道引述、个人专栏和年度海选各有范围；最早一次中文谐音写法和原始视频首发仍待定位。")
        self.assertEqual(self.entry["aliases"], ["好自为之空耳","我劝你耗子尾汁"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-haozhi", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-haozhi" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class LittleBirdVodkaEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-little-bird-vodka")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-little-bird-mnw-2020", "https://www.mnw.cn/keji/internet/2278355.html", "full",
             "闽南网页面标2020年5月8日，来源为新趣头条。正文把“小鸟伏特加”解释为短视频作者“新二的快乐生活”在表演中临时起的名字。",
             "只采当时的用语名称与表演归属，不据其后段断言所用饮料、真实酒类产品、消费方法或首发平台。",
             ["origin","meaning","date"], "同期文章支持舞台化名称的报道归属，5月8日是转载页日期。"),
            ("mid-src-bird", "https://www.bilibili.com/video/BV1je411W79k/", "metadata",
             "站方索引所见题名含“小鸟伏特加”和‘官方合作曲’，标2020年5月14日投稿；索引所见简介注明歌名《新二神曲》。",
             "只采索引所见的现题、投稿日和简介曲名；合作为稿件自述，不据此确认签约、音轨、词句写入时间或平台发售。",
             ["platform_usage"], "索引有投稿日期、题名和简介曲名；投稿日期与题名写入、音轨使用和曲目发行分开。"),
            ("mid-src-little-bird-jicidian2020", "https://m.thepaper.cn/baijiahao_7565358", "full",
             "2020年5月26日澎湃号刊载的专访，记者在开篇用“小鸟伏特加”举例，称该例短视频中的道具饮料是水。",
             "水的说法属于记者对该例表演的描述，区别于受访者原话，亦不概括同一创作者的其他稿件。",
             ["meaning","date"], "水是记者在导语中对所举表演的描述，不是受访者对用语来源的证词。"),
        )
        shared = ()
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "uncertain"))
        self.assertEqual(origin["summary"], "2020年5月8日，闽南网转载的新趣头条文章把“小鸟伏特加”解释为短视频作者“新二的快乐生活”在表演里起的名字。B站索引中标5月14日投稿的拼音师稿件以这句话题名，现简介写曲名《新二神曲》。5月26日澎湃号所载专访的记者在开篇举这个词为例，并称该例视频使用的是水。")
        self.assertEqual(self.entry["meaning"], "短视频作者“新二的快乐生活”在表演里给道具起的饮品名，后来也被用在音乐二创的题名里。")
        self.assertEqual(self.entry["notes"], "两篇5月报道记录短视频语境；《新二神曲》的站内线索限稿件索引所见元数据。“官方合作”是现题中的自述，原始表演首发、音轨及正文层面的站内用例仍是不同证据。")
        self.assertEqual(self.entry["aliases"], [])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-little-bird-vodka", "partial", ["platform_usage"], "unknown"))
        cells = [c for c in result["cells"] if "mid-little-bird-vodka" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])


class MartialEtiquetteEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from atlas import load_catalogue

        cls.entries, cls.sources, _ = load_catalogue(ROOT)
        cls.entry = next(e for e in cls.entries if e["id"] == "mid-martial-etiquette")
        cls.refs = {ref["source_id"]: ref for ref in cls.entry["evidence"]}

    def test_scope_and_provenance_of_each_source(self):
        rows = (
            ("mid-src-martial-sina-tech-2020", "https://k.sina.cn/article_2025306453_78b7b95502000qw0u.html", "full",
             "新浪看点页面标2020年11月19日；T哥小站在文章中转引科技竞争二创示例，并自行借完整句评论动画票房。",
             "科技竞争段是文章所引的二创例，动画票房段是作者用语；报道并不提供二创原件。",
             ["meaning","date"], "作者自行用词的段落与文章转引的二创分开。"),
            ("mid-src-haozhi-netease-sample2020", "https://m.thepaper.cn/newsDetail_forward_10069980", "full",
             "网易数读2020年11月21日发表采样分析：弹幕样本中“耗子尾汁（好自为之）”和“越来越离谱”在11月初增长；在所采相关视频的标签中，“年轻人不讲武德”出现最频繁。",
             "弹幕趋势与视频标签是两种样本结论；10月28日的样本节点指另一短句，不代表本词首发。文中样本不能代替平台全量或某条弹幕的发送记录。",
             ["date","platform_usage"], "完整句是该文所采相关B站视频中最常见的标签，不是弹幕频次、全站标签统计或原标签写入时间。"),
            ("mid-src-martial-bili-people-review-2020", "https://www.bilibili.com/opus/462615626146854054", "full",
             "B站页面标2020年11月28日，发布账户为光明日报，文末署人民日报客户端秦川，现正文议论中使用“年轻人不讲武德”。",
             "是站内转载的媒体评论文字；不把转载方和原作者混为一谈，也不把评论判断、涉及具体事实的指控或打斗内容当释义依据。",
             ["meaning","platform_usage","date"], "确证公开B站专栏文字里的完整词形；所述评论不等于站方公告。"),
            ("mid-src-martial-bili-idiom-2021", "https://www.bilibili.com/opus/532040757428234388", "full",
             "页面标2021年6月3日，现正文第1节以‘年轻人不讲武德’作小标题，并把它用于自己写的课堂算术问答示例。",
             "只采用作者的题项、释义范围和作者示例，不把虚构对白当真实课堂争执、原视频发言或弹幕。",
             ["meaning","platform_usage"], "现文场景说明可用于非比武的轻松反话，区别新闻转述。"),
        )
        shared = (
            ("mid-src-baoguoma", ["origin","meaning","date"], "2020年11月27日报道转引自述中的完整词形，并记述相关措辞的二创与转用；1月5日是报道回溯。"),
            ("mid-src-words20", ["date"], "澎湃2020年12月16日的报道记录一个合句在《语言文字周报》海选呼声较高、未进入该年度正式十大。"),
        )
        self.assertEqual(set(self.refs), {r[0] for r in rows} | {r[0] for r in shared})
        for sid, url, access, supports, limits, claims, note in rows:
            with self.subTest(source_id=sid):
                source = self.sources[sid]
                self.assertEqual((source["url"], source["access_level"]), (url, access))
                self.assertEqual((source["supports"], source["limitations"]), (supports, limits))
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))
        for sid, claims, note in shared:
            with self.subTest(source_id=sid):
                self.assertEqual((self.refs[sid]["claims"], self.refs[sid]["note"]), (claims, note))

    def test_summary_and_index_do_not_promote_dates_or_transmission(self):
        origin = self.entry["origin"]
        self.assertEqual((origin["date"], origin["precision"], origin["bilibili_role"]),
                         (None, "unknown", "amplifier"))
        self.assertEqual(origin["summary"], "页面标2020年11月19日的新浪看点署名文转引科技竞争的二创例，作者自己又借这句话评论动画票房。11月21日，网易数读报告它是所采相关B站视频中出现最频繁的标签。11月27日，《羊城晚报》转引马保国自拍视频中的说法，并报道相关B站二创。页面标11月28日的B站光明日报账号转载人民日报客户端评论，现文使用整句。澎湃新闻12月16日报道含该词的合句在《语言文字周报》海选获支持但未入选；页面标2021年6月3日的B站专栏又将它用在虚构的课堂问答中。")
        self.assertEqual(self.entry["meaning"], "从马保国自述中的责备句衍生，用一本正经的口吻开玩笑，说对方不按预期规矩做事。后来也可调侃令人意外的竞争局面，不是在评价整个年龄群。")
        self.assertEqual(self.entry["notes"], "2020年的报道转引和样本记录说明传播，原始自述视频的初次公开与具体词形首用仍待定位。站内样本标签、评论转载、作者例句和年度海选分别给出不同证据。")
        self.assertEqual(self.entry["aliases"], ["不讲武德"])
        result = matrix()
        queue = next(item for item in result["research_queue"] if item["entry_id"] == self.entry["id"])
        self.assertEqual((queue["entry_id"], queue["status"], queue["missing_full_claims"], queue["date_precision"]),
                         ("mid-martial-etiquette", "partial", [], "unknown"))
        cells = [c for c in result["cells"] if "mid-martial-etiquette" in c["date_supported_entry_ids"]]
        self.assertEqual([(c["year"], c["category"]) for c in cells], [])

    def test_rights_remain_attributed_and_link_only(self):
        ledger = ROOT / "references" / "rights.json"
        rights = {r["source_id"]: r for r in json.loads(ledger.read_text(encoding="utf-8"))["sources"]}
        for sid in self.refs:
            with self.subTest(source_id=sid):
                self.assertFalse(rights[sid]["relicensed_by_project"])
                self.assertFalse(rights[sid]["bundled_full_work"])
