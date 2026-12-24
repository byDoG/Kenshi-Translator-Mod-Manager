import sys, tempfile, pathlib, os, ctypes, unittest
from unittest.mock import patch, Mock
sys.path.insert(0,str((pathlib.Path(__file__).resolve().parents[1] / 'KenshiTranslator-v1.4 Win+SteamDeck' / 'prog')))
import run_kenshi as r
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.base=pathlib.Path(self.tmp.name)/'Steam Library'/ 'steamapps'; self.game=self.base/'common'/'Kenshi'; self.game.mkdir(parents=True); self.normal=self.game/'kenshi_x64.exe'; self.normal.touch(); self.compat=self.game/'RE_Kenshi'/'kenshi_x64.exe'; self.compat.parent.mkdir(); self.local=self.game/'mods'/'KenshiTranslator'/'prog'; self.local.mkdir(parents=True); self.workshop=self.base/'workshop'/'content'/'233860'/'123456'/'prog'; self.workshop.mkdir(parents=True)
 def plugin(self,contents): (self.game/'Plugins_x64.cfg').write_text(contents)
 def test_local(self): self.assertEqual(r.find_game_root(self.local),self.game)
 def test_workshop(self): self.assertEqual(r.find_game_root(self.workshop),self.game)
 def test_normal(self): self.assertEqual(r.choose_game_exe(self.game),self.normal)
 def test_re_compatible(self): self.compat.touch(); self.plugin('Plugin=RE_Kenshi\n'); self.assertEqual(r.choose_game_exe(self.game),self.compat)
 def test_re_disabled(self): self.compat.touch(); self.plugin('#Plugin=RE_Kenshi\n'); self.assertEqual(r.choose_game_exe(self.game),self.normal)
 def test_re_older(self): self.plugin('Plugin=RE_Kenshi\n'); self.assertEqual(r.choose_game_exe(self.game),self.normal)
 def test_gog(self):
  self.normal.unlink(); gog=self.game/'kenshi_GOG_x64.exe'; gog.touch(); compat=self.compat.with_name(gog.name); compat.touch(); self.plugin(' Plugin = RE_Kenshi\n'); self.assertEqual(r.choose_game_exe(self.game),compat)
 def test_missing(self): self.normal.unlink(); self.assertIsNone(r.find_game_root(self.local))
 def test_direct_command(self):
  with patch.object(r.subprocess,'Popen') as p: r.launch_windows_game(self.compat,self.game); self.assertEqual(p.call_args.args[0],[str(self.compat)]); self.assertEqual(p.call_args.kwargs['cwd'],str(self.game))
 def test_frozen_dll_reset(self):
  dll=Mock(return_value=1); lib=Mock(); lib.kernel32.SetDllDirectoryW=dll; bundle=str(self.game/'_MEI');
  with patch.object(sys,'frozen',True,create=True), patch.object(sys,'_MEIPASS',bundle,create=True), patch.object(ctypes,'windll',lib,create=True), patch.dict(os.environ,{'PATH':bundle+os.pathsep+'/normal', '_PYI_ARCHIVE_FILE':'old'}), patch.object(r.subprocess,'Popen') as p:
   r.launch_windows_game(self.compat,self.game); self.assertEqual([x.args for x in dll.call_args_list],[(None,),(bundle,)]); self.assertEqual(p.call_args.kwargs['env']['PATH'],'/normal'); self.assertNotIn('_PYI_ARCHIVE_FILE',p.call_args.kwargs['env'])
 def test_dll_restore_on_error(self):
  dll=Mock(return_value=1); lib=Mock(); lib.kernel32.SetDllDirectoryW=dll
  with patch.object(sys,'frozen',True,create=True), patch.object(sys,'_MEIPASS','bundle',create=True), patch.object(ctypes,'windll',lib,create=True), patch.object(r.subprocess,'Popen',side_effect=OSError('failure')):
   with self.assertRaises(OSError): r.launch_windows_game(self.compat,self.game)
   self.assertEqual([x.args for x in dll.call_args_list],[(None,),('bundle',)])
 def test_monitor_failure(self):
  proc=Mock(); proc.poll.side_effect=[None,42]; root=Mock()
  with patch.object(r,'write_launch_log'), patch.object(r,'launch_error') as err:
   r.monitor_game(proc,root); cb=root.after.call_args.args[1]; cb(); root.withdraw.assert_called_once(); cb(); root.destroy.assert_called_once(); err.assert_not_called()
 def test_launcher_closed_immediately(self):
  proc=Mock(); proc.poll.return_value=0xC000041D; root=Mock()
  with patch.object(r,'write_launch_log') as log, patch.object(r,'launch_error') as err:
   r.monitor_game(proc,root); root.after.call_args.args[1](); err.assert_not_called(); root.destroy.assert_not_called(); root.withdraw.assert_not_called(); self.assertIn('C000041D',log.call_args.args[0])
 def test_re_shutdown_code(self):
  proc=Mock(); proc.poll.side_effect=[None,0xC000041D]; root=Mock()
  with patch.object(r,'write_launch_log') as log, patch.object(r,'launch_error') as err:
   r.monitor_game(proc,root); cb=root.after.call_args.args[1]; cb(); cb(); err.assert_not_called(); root.destroy.assert_called_once(); self.assertIn('C000041D',log.call_args.args[0])
 def test_monitor_success(self):
  proc=Mock(); proc.poll.side_effect=[None,0]; root=Mock()
  with patch.object(r,'write_launch_log'), patch.object(r,'launch_error') as err:
   r.monitor_game(proc,root); cb=root.after.call_args.args[1]; cb(); cb(); root.destroy.assert_called_once(); err.assert_not_called()
if __name__=='__main__': unittest.main(verbosity=2)
