"""20 representative delivery addresses across 8 Mexican cities.

Selection criteria:
- Geographic diversity: 8 cities covering north (Tijuana, Monterrey),
  center (CDMX, Puebla, Queretaro, Guadalajara), and southeast
  (Merida, Cancun) regions.
- Urban density mix: high-density commercial zones (Reforma, Polanco,
  Masaryk), mid-density residential (Roma Norte, Del Valle, Monraz),
  and university/tech corridors (Tecnologico, Universidad).
- Platform coverage: all addresses are within delivery zones for Rappi
  and Uber Eats in Mexico.
- Population weight: CDMX (5 addresses) and Monterrey/Guadalajara
  (4 each) reflect their larger delivery market share.
"""

LOCATIONS = [
    # CDMX
    {"address": "Av. Paseo de la Reforma 222, Juárez, Cuauhtémoc, 06600 CDMX", "lat": 19.4284, "lng": -99.1556},
    {"address": "Av. Insurgentes Sur 1602, Crédito Constructor, Benito Juárez, 03940 CDMX", "lat": 19.3784, "lng": -99.1773},
    {"address": "Av. Presidente Masaryk 460, Polanco V Secc, Miguel Hidalgo, 11560 CDMX", "lat": 19.4333, "lng": -99.1948},
    {"address": "Calle Álvaro Obregón 182, Roma Norte, Cuauhtémoc, 06700 CDMX", "lat": 19.4167, "lng": -99.1621},
    {"address": "Av. Universidad 1000, Santa Cruz Atoyac, Benito Juárez, 03310 CDMX", "lat": 19.3689, "lng": -99.1622},
    # Monterrey
    {"address": "Av. Vasconcelos 345 Ote, Residencial San Agustín, San Pedro Garza García, 66260 N.L.", "lat": 25.6498, "lng": -100.3570},
    {"address": "Calzada del Valle 400, Del Valle, San Pedro Garza García, 66220 N.L.", "lat": 25.6534, "lng": -100.3388},
    {"address": "Av. Eugenio Garza Sada 2501 Sur, Tecnológico, Monterrey, 64849 N.L.", "lat": 25.6507, "lng": -100.2895},
    {"address": "Av. Lázaro Cárdenas 1000, Valle del Mirador, Monterrey, 64910 N.L.", "lat": 25.6350, "lng": -100.3156},
    # Guadalajara
    {"address": "Av. Vallarta 3959, Don Bosco Vallarta, Zapopan, 45049 Jal.", "lat": 20.6849, "lng": -103.4098},
    {"address": "Av. Patria 1501, Jardines de Guadalupe, Zapopan, 45030 Jal.", "lat": 20.6801, "lng": -103.4172},
    {"address": "Av. López Mateos Sur 2375, Ciudad del Sol, Zapopan, 45050 Jal.", "lat": 20.6555, "lng": -103.4133},
    {"address": "Av. México 3370, Monraz, Guadalajara, 44670 Jal.", "lat": 20.6893, "lng": -103.3830},
    # Puebla
    {"address": "Blvd. Héroes del 5 de Mayo 203, Huexotitla, Puebla, 72534 Pue.", "lat": 19.0336, "lng": -98.2173},
    {"address": "Av. Juárez 1510, Centro, Puebla, 72000 Pue.", "lat": 19.0445, "lng": -98.2016},
    # Querétaro
    {"address": "Blvd. Bernardo Quintana 300, Centro Sur, Querétaro, 76090 Qro.", "lat": 20.5870, "lng": -100.3930},
    {"address": "Av. 5 de Febrero 1351, Tecnológico, Querétaro, 76100 Qro.", "lat": 20.5868, "lng": -100.4093},
    # Mérida
    {"address": "Calle 60 Norte 490, Centro, Mérida, 97000 Yuc.", "lat": 20.9752, "lng": -89.6167},
    # Cancún
    {"address": "Blvd. Kukulcán Km 12.5, Zona Hotelera, Cancún, 77500 Q.R.", "lat": 21.1285, "lng": -86.7512},
    # Tijuana
    {"address": "Blvd. Agua Caliente 4558, Aviación, Tijuana, 22420 B.C.", "lat": 32.5130, "lng": -117.0135},
]
