(()=> {
  const $ = id => document.getElementById(id);
  const canvas = $('graficaHistorialVibracion');
  const ctx = canvas.getContext('2d');
  let historial = [];

  function dibujar() {
    const dpr = window.devicePixelRatio || 1;
    const ancho = canvas.clientWidth || 650;
    const alto = canvas.clientHeight || 270;
    canvas.width = Math.round(ancho * dpr);
    canvas.height = Math.round(alto * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, ancho, alto);

    const estilos = getComputedStyle(document.documentElement);
    const texto = estilos.getPropertyValue('--mut').trim() || '#657b8c';
    const linea = estilos.getPropertyValue('--line').trim() || '#d8e3eb';
    const izquierda = 42, derecha = 12, arriba = 16, abajo = 32;
    const anchoGrafica = ancho - izquierda - derecha;
    const altoGrafica = alto - arriba - abajo;
    const maximo = Math.max(4, Math.ceil(Math.max(0, ...historial.map(x => Math.max(x.sensor_1, x.sensor_2))) / 4) * 4);

    ctx.font = '11px system-ui';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for (let i = 0; i <= 4; i++) {
      const y = arriba + altoGrafica * i / 4;
      ctx.strokeStyle = linea;
      ctx.beginPath();
      ctx.moveTo(izquierda, y);
      ctx.lineTo(ancho - derecha, y);
      ctx.stroke();
      ctx.fillStyle = texto;
      ctx.fillText(String(Math.round(maximo * (1 - i / 4))), izquierda - 8, y);
    }

    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    [0, 6, 12, 18, 23].forEach(i => {
      const x = izquierda + anchoGrafica * i / 23;
      const fecha = new Date(historial[i]?.hora);
      const etiqueta = Number.isNaN(fecha.getTime()) ? '' : fecha.toLocaleTimeString('es-MX', {hour:'2-digit', minute:'2-digit'});
      ctx.fillStyle = texto;
      ctx.fillText(etiqueta, x, arriba + altoGrafica + 9);
    });

    function trazar(campo, color) {
      if (!historial.length) return;
      ctx.strokeStyle = color;
      ctx.lineWidth = 2.4;
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.beginPath();
      historial.forEach((fila, i) => {
        const x = izquierda + anchoGrafica * i / Math.max(1, historial.length - 1);
        const y = arriba + altoGrafica - (Number(fila[campo]) / maximo) * altoGrafica;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    }

    trazar('sensor_1', '#247c98');
    trazar('sensor_2', '#d99a2b');
    if (!historial.length) {
      ctx.fillStyle = texto;
      ctx.textAlign = 'center';
      ctx.fillText('Todavía no hay eventos registrados', ancho / 2, alto / 2);
    }
  }

  function mostrarHoras(filas) {
    const contenedor = $('vibHoras');
    contenedor.replaceChildren();
    if (!filas.length) {
      const vacio = document.createElement('p');
      vacio.className = 'muted';
      vacio.textContent = 'Todavía no hay eventos registrados.';
      contenedor.appendChild(vacio);
      return;
    }
    filas.slice().reverse().forEach(fila => {
      const elemento = document.createElement('div');
      elemento.className = 'vib-hour-item';
      const fecha = new Date(fila.hora);
      const etiqueta = document.createElement('span');
      etiqueta.textContent = fecha.toLocaleString('es-MX', {day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit'});
      const total = document.createElement('strong');
      total.textContent = Number(fila.total).toLocaleString('es-MX');
      const detalle = document.createElement('small');
      detalle.textContent = 'Sensor 1: ' + fila.sensor_1 + ' · Sensor 2: ' + fila.sensor_2;
      elemento.append(etiqueta, total, detalle);
      contenedor.appendChild(elemento);
    });
  }

  async function cargar() {
    try {
      const respuesta = await fetch('/api/sensores/vibracion/historial', {cache:'no-store'});
      const datos = await respuesta.json();
      if (!respuesta.ok || !datos.ok) throw new Error(datos.error || 'No se pudo cargar el historial.');
      historial = datos.historial || [];
      $('vibTotal').textContent = Number(datos.total_eventos || 0).toLocaleString('es-MX');
      $('vibPromedio').textContent = Number(datos.promedio_por_hora || 0).toFixed(2);
      $('vibMaximo').textContent = Number(datos.maximo_por_hora || 0).toLocaleString('es-MX');
      $('vibMinimo').textContent = Number(datos.minimo_por_hora || 0).toLocaleString('es-MX');
      $('vibHistorialInfo').textContent = datos.total_eventos
        ? datos.total_eventos + ' evento(s) guardados en las últimas 24 horas. El registro se conserva en la Raspberry Pi.'
        : 'No hay eventos registrados en las últimas 24 horas. El historial comenzará al detectar vibraciones.';
      mostrarHoras(historial);
      dibujar();
    } catch (error) {
      $('vibHistorialInfo').textContent = error.message;
    }
  }

  cargar();
  window.addEventListener('resize', dibujar);
  setInterval(cargar, 60000);
})();