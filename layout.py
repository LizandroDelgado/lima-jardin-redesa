"""Propuesta de distribución de amenidades (coordenadas locales u, v en metros).
u: a lo largo de la avenida (poniente→oriente); v: hacia el norte. Barda sur en v=0."""
LAYOUT = {
 'sur': {  # franja sur F3/F2: u 20–158, v 0–10
  'titulo': 'Parque lineal sur · Fracciones 3 y 2  (138 × 10 m)',
  'bbox': (18, 160, -1, 11.5),
  'items': [
   ('paseo',   dict(pts=[(20,1.8),(30,1.6),(40,2.2),(52,1.8),(58,3.4),(64,4.2),(70,3.4),(76,1.2),(104,1.2),(108,3.4),(114,4.2),(120,3.4),(126,1.6),(140,2.0),(158,1.8)], w=1.8), 'Paseo'),
   ('juegos',  dict(rect=(21,43,3.5,9.7)), 'Juegos infantiles 22 × 6 m'),
   ('gazebo',  dict(c=(50,6.4), r=2.6), 'Gazebo lounge'),
   ('asadores',dict(rect=(60,66.6,7.6,8.4)), 'Asadores'),
   ('plaza',   dict(rect=(59,69,0.6,3.6)), None),
   ('arbol',   dict(c=(64,2.4), r=3.0), 'Plaza con primavera'),
   ('banos',   dict(rect=(72,80.5,7.6,9.6)), 'Baños H / M'),
   ('club',    dict(rect=(72,80.5,4.2,7.6)), 'Casa club'),
   ('deck',    dict(rect=(81,105.5,2.6,9.8)), None),
   ('alberca', dict(rect=(82.5,100.5,3.6,7.6), asoleadero=(82.5,85.0)), 'Alberca principal 18 × 4 m'),
   ('jacuzzi', dict(c=(102.8,5.6), r=1.35), 'Jacuzzi'),
   ('camastros', dict(u0=86, u1=100, v=8.9, n=6), None),
   ('fuente',  dict(c=(114,6.2), r=2.6), 'Plaza fuente'),
   ('pergola', dict(rect=(123,137,4.0,9.4)), 'Terraza comedor'),
   ('asadores',dict(rect=(139.5,146.5,7.6,8.4)), 'Asadores'),
   ('fogatero',dict(c=(151.5,6.0), r=2.9), 'Lounge fogatero'),
  ]},
 'av1': {  # área verde 1 (F1)
  'titulo': 'Área verde 1 · Club Temazcal y alberca  (≈1,170 m²)',
  'bbox': (230, 322, -16.5, 1.5),
  'items': [
   ('paseo',   dict(pts=[(234,-1.4),(318,-1.4)], w=1.6), 'Paseo'),
   ('temazcal',dict(c=(243,-8.6), r=1.8), 'Temazcal'),
   ('zen',     dict(rect=(237,250,-13.8,-3.5)), 'Jardín zen'),
   ('palapa',  dict(c=(258.5,-8.0), r=4.0), 'Palapa lounge'),
   ('asadores',dict(rect=(266,273,-11.6,-10.8)), 'Asadores'),
   ('banos',   dict(rect=(265.5,273,-7.4,-3.8)), 'Baños'),
   ('deck',    dict(rect=(276.5,304.5,-12.4,-3.0)), None),
   ('alberca', dict(rect=(279,300,-10.4,-5.6), asoleadero=(279,281.5)), 'Alberca 21 × 4.8 m'),
   ('jacuzzi', dict(c=(302.4,-8.0), r=1.3), 'Jacuzzi'),
   ('camastros', dict(u0=283, u1=298, v=-4.2, n=6), None),
   ('palmar',  dict(pts=[(306,-4),(309,-8),(312,-4.5),(307.5,-11.5),(313,-10.5),(316.5,-7.5),(318,-4.5),(314.5,-2.9),(236,-14.4),(252,-13.9),(264,-13.6),(253,-3.2),(262,-3.2),(270,-13.0),(274,-5.5)]), '15 palmas'),
  ]},
 'av2': {  # área verde 2
  'titulo': 'Área verde 2 · Terraza mirador con alberca  (≈570 m²)',
  'bbox': (216, 260, 58.5, 79),
  'items': [
   ('paseo',   dict(pts=[(219,61.0),(257,61.0)], w=1.6), 'Paseo'),
   ('pergola', dict(rect=(220.5,230.5,63.0,69.0)), 'Pérgola lounge'),
   ('deck',    dict(rect=(232.5,251.5,62.2,70.2)), None),
   ('alberca', dict(rect=(235,249,63.8,67.8), asoleadero=(235,237)), 'Alberca 14 × 4 m'),
   ('camastros', dict(u0=237, u1=248, v=69.2, n=5), None),
   ('fogatero',dict(c=(254.5,66.0), r=2.2), 'Fogatero'),
   ('banos',   dict(rect=(233,239,70.8,73.4)), 'Baños H / M'),
   ('arbol',   dict(c=(225.5,71.5), r=3.5), 'Parota'),
  ]},
}
