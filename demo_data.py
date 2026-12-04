from math import hypot


# Şematik noktalar. Coğrafi koordinat veya Google Maps sonucu içermez.
DEMO_POINTS = (
    (0.8, 0.8), (1.0, 5.4), (1.6, 6.1), (2.1, 4.1), (3.3, 5.1),
    (3.4, 3.5), (4.7, 4.5), (5.3, 3.2), (6.1, 5.2), (8.8, 5.0),
    (7.9, 4.2), (7.3, 3.9), (7.9, 2.8), (7.0, 1.1), (6.3, 2.5),
)


def demo_distance_matrix() -> list[list[int]]:
    """Yapay yönlü mesafe matrisi (metre): şematik uzaklık + yöne bağlı küçük sapmalar."""
    return [
        [
            0 if i == j else round(720 * hypot(x1 - x0, y1 - y0)) + 65 * (j < i) + 35 * ((i + 2 * j) % 5)
            for j, (x1, y1) in enumerate(DEMO_POINTS)
        ]
        for i, (x0, y0) in enumerate(DEMO_POINTS)
    ]
