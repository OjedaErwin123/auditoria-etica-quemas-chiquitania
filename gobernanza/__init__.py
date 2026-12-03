"""
Prototipo de la capa de gobernanza del SAQ-M (grupo E de la revisión).

El SAQ-M es hipotético; estos módulos convierten en código y en pruebas
automatizadas los controles que el informe antes solo describía:

  modelo_deteccion  curva de detección con incertidumbre (para la ficha de alerta)
  ficha_alerta      explicación local de cada alerta, con incertidumbre y avisos
  registro          registro de auditoría encadenado por hash + bóveda de datos personales
  flujo             procedimiento de verificación, notificación y apelación como máquina
                    de estados con control de roles, separación de funciones y plazos
  mapa              mapa de detectabilidad (FRP50) por pasada

Lo que NO hacen: no se validaron con una institución, con inspectores ni con
personas afectadas; los plazos y roles son propuestas; la base jurídica
requiere revisión legal.
"""
