import os
import sys
import unittest
import tempfile
from unittest.mock import patch,Mock
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import attribution as a
from gpu_processes import parse_fdinfo, parse_pmon, engine_rate


class AttributionTests(unittest.TestCase):
    def test_historical_top_names_are_frozen_and_bounded(self):
        rows=[dict(pid=i,label=f'App {i}',cpu=i,memory=i,read=i,write=i,partial=[]) for i in range(10)]
        details=a.system_details(rows,1)['cpu']
        rows[-1]['label']='Reused PID'; rows[-1]['cpu']=0
        text=a.tooltip(1700000000,'91% CPU',details)
        self.assertIn('App 9 · PID 9',text)
        self.assertNotIn('Reused PID',text)
        self.assertEqual(sum('PID ' in line for line in details),5)
        self.assertIn('2023-',text)

    def test_missing_attribution_not_made_up(self):
        details=a.system_details([],0)
        self.assertIn('unavailable',' '.join(details['network']))
        self.assertIn('correlation',' '.join(details['temperature']))
        self.assertIn('First sample',' '.join(details['cpu']))

    def test_pointer_uses_drawn_time_axis_and_rejects_gaps(self):
        points=[(90,[1]),(91,[90]),(92,[2]),(96,[None]),(100,[3])]
        # width 164 -> plot spans x=56..156, one second per pixel.
        self.assertEqual(a.nearest(points,147,164,100,100)[0],91)
        self.assertIsNone(a.nearest(points,152,164,100,100))
        self.assertIsNone(a.nearest(points,10,164,100,100))
        self.assertIsNone(a.nearest(points,156,164,100,120))

    def test_partial_values_and_control_characters(self):
        lines=a.leaders([dict(pid=2,label='App\nName',cpu=10,partial=['cpu'])],'cpu',str)
        self.assertEqual(lines,('App Name · PID 2: ≥ 10',))

    def test_drm_counter_parser(self):
        parsed=parse_fdinfo('drm-pdev: 0000:05:00.0\ndrm-client-id: 12\ndrm-engine-gfx: 900000000 ns\ndrm-memory-vram: 500 KiB\n')
        self.assertEqual(parsed,('0000:05:00.0','12',{'gfx':900000000},512000))
        self.assertIsNone(parse_fdinfo('pos: 0\n'))

    def test_engine_rate_baseline_reset_and_parallel_engines(self):
        self.assertIsNone(engine_rate({'gfx':100},None,1))
        self.assertIsNone(engine_rate({'gfx':1},{'gfx':2},1))
        self.assertIsNone(engine_rate({'gfx':2},{'gfx':1},0))
        self.assertIsNone(engine_rate({'gfx':100},{'gfx':1},30))
        self.assertEqual(engine_rate({'gfx':2_000_000_000,'compute':1_000_000_000},{'gfx':0,'compute':0},2),150)

    def test_drm_shared_descriptors_count_once_and_reused_pid_is_rejected(self):
        import gpu_processes as g
        ident='0000:05:00.0'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); proc=root/'7'; (proc/'fd').mkdir(parents=True); (proc/'fdinfo').mkdir()
            (proc/'stat').write_text('111')
            for fd in ('3','4'):
                (proc/'fd'/fd).symlink_to('/dev/dri/renderD128')
                (proc/'fdinfo'/fd).write_text(f'drm-pdev: {ident}\ndrm-client-id: 12\ndrm-engine-gfx: 1000000000 ns\ndrm-memory-vram: 64 KiB\n')
            group={'pid':7,'key':('app',7,111),'label':'Example','members':[{'pid':7}]}
            with patch.multiple(g.processes,snapshot=Mock(return_value={7:{'start':111}}),metrics=Mock(return_value=[]),group_applications=Mock(return_value=[group]),parse_stat=lambda text:{'start':int(text)}), patch.object(g.time,'monotonic',return_value=2), patch.object(g,'_PREVIOUS',{(ident,'12'):(1,{'gfx':0},(7,111))}), patch.object(g.subprocess,'run',side_effect=AssertionError('Unexpected live probe')):
                device={'id':ident,'driver':'amdgpu'}
                g.collect([device],root)
                self.assertIn('Example · PID 7: 64.0 KiB',device['memory_details'])
                self.assertIn('Example · PID 7: 100.0% engine-time',device['usage_details'])
                (proc/'stat').write_text('112')
                device={'id':ident,'driver':'amdgpu'}
                g.collect([device],root)
                self.assertNotIn('Example',' '.join(device['usage_details']))
                self.assertNotIn('Example',' '.join(device['memory_details']))

    def test_nvidia_dash_is_unknown_not_zero_or_memory_based(self):
        rows=parse_pmon('# gpu pid type sm mem enc dec jpg ofa fb ccpm command\n0 42 G - - - - - - 103 0 app\n0 43 C 82 9 0 0 0 0 200 0 worker\n')
        self.assertIsNone(rows[0]['usage'])
        self.assertEqual(rows[0]['memory'],103*2**20)
        self.assertEqual(rows[1]['usage'],82)
        self.assertEqual(parse_pmon('# gpu pid type sm fb command\n0 - - - - -'),[])


@unittest.skipUnless(os.environ.get('SYOBS_GTK_TESTS')=='1','GTK opt-in')
class ChartTests(unittest.TestCase):
    def test_real_chart_tooltip_clear_and_eviction(self):
        from app import Chart
        chart=Chart('CPU','total',100)
        for i in range(1205): chart.push(i,[i%100],str(i),(f'App at {i}',),1700000000+i)
        self.assertEqual(len(chart.points),1200)
        self.assertEqual(len(chart.annotations),1200)
        self.assertNotIn(0,chart.annotations)
        chart.draw_end=1204
        class Area:
            def get_width(self): return 164
            def get_height(self): return 135
        class Tooltip:
            def set_text(self,value): self.text=value
        tooltip=Tooltip()
        self.assertTrue(chart.query_tooltip(Area(),156,60,False,tooltip))
        self.assertIn('App at 1204',tooltip.text)
        chart.clear()
        self.assertEqual(len(chart.annotations),0)
        self.assertFalse(chart.query_tooltip(Area(),156,60,False,tooltip))


if __name__=='__main__': unittest.main()
