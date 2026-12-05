"""Prove del segnale di benessere: riconoscimento frasi gravi e registrazione dell'avviso (senza Telegram)."""
import pathlib, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import server


class TestBienestar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._db = server.DB
        server.DB = pathlib.Path(self.tmp.name) / 'test.sqlite3'
        server.init()

    def tearDown(self):
        server.DB = self._db
        self.tmp.cleanup()

    def test_frasi_gravi_riconosciute(self):
        for frase in ('No puedo más con todo esto', 'me quiero morir', 'tengo un ataque de pánico ahora'):
            self.assertTrue(server.grave(frase), frase)
        for frase in ('hoy estoy cansada', 'el gato es muy mono', 'mañana voy al médico'):
            self.assertFalse(server.grave(frase), frase)

    def test_avisar_registra_senza_telegram(self):
        pid, token = server.add_pet('Prova', 20)
        pet = server.authenticate(token)
        server.avisar(pet)  # TELEGRAM_* assenti: deve solo registrare, mai sollevare
        with server.connect() as c:
            righe = c.execute('SELECT pet_id, delivered FROM avisos').fetchall()
        self.assertEqual(len(righe), 1)
        self.assertEqual(righe[0]['pet_id'], pid)
        self.assertEqual(righe[0]['delivered'], 0)


if __name__ == '__main__':
    unittest.main()
