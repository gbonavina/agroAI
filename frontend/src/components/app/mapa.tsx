"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { Ponto } from "@/lib/geo";
import type { Talhao } from "@/lib/tipos";

/** o que é do usuário no mapa */
const DESTAQUE = "var(--broto)";
const BRASIL: L.LatLngBoundsExpression = [[-33.8, -74], [5.3, -34.8]];

const paraLatLng = ([lon, lat]: Ponto): L.LatLngTuple => [lat, lon];
const icone = (classe: string, tamanho: number) =>
  L.divIcon({ className: classe, iconSize: [tamanho, tamanho] });

export type ModoMapa = "ver" | "desenhar" | "editar";

export default function Mapa({
  talhoes,
  selecionado,
  centro,
  modo,
  cantos,
  aoSelecionar,
  aoMudarCantos,
}: {
  talhoes: Talhao[];
  selecionado: number | null;
  /** onde abrir quando a fazenda ainda não tem talhões */
  centro: Ponto | null;
  modo: ModoMapa;
  cantos: Ponto[];
  aoSelecionar: (id: number) => void;
  aoMudarCantos: (cantos: Ponto[]) => void;
}) {
  const caixa = useRef<HTMLDivElement>(null);
  const mapa = useRef<L.Map | null>(null);
  const enquadrou = useRef(false);
  const arrastando = useRef(false);

  // Os ouvintes do Leaflet são ligados uma vez e leem sempre os valores atuais daqui.
  const atual = useRef({ modo, cantos, aoSelecionar, aoMudarCantos });
  useEffect(() => {
    atual.current = { modo, cantos, aoSelecionar, aoMudarCantos };
  });

  useEffect(() => {
    const m = L.map(caixa.current!, { zoomControl: false, doubleClickZoom: false });
    L.control.zoom({ position: "bottomright", zoomInTitle: "Aproximar", zoomOutTitle: "Afastar" }).addTo(m);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 19,
      maxNativeZoom: 17,
      attribution: "Imagem: Esri, Maxar, Earthstar Geographics",
    }).addTo(m);
    m.fitBounds(BRASIL);
    m.on("click", (e) => {
      const { modo, cantos, aoMudarCantos } = atual.current;
      if (modo === "desenhar") aoMudarCantos([...cantos, [e.latlng.lng, e.latlng.lat]]);
    });
    const tamanho = new ResizeObserver(() => m.invalidateSize());
    tamanho.observe(caixa.current!);
    mapa.current = m;
    return () => {
      tamanho.disconnect();
      m.remove();
      mapa.current = null;
      enquadrou.current = false;
    };
  }, []);

  // Enquadra uma vez: nos talhões ou, sem eles, no município.
  useEffect(() => {
    const m = mapa.current;
    if (!m || enquadrou.current) return;
    if (talhoes.length) {
      m.fitBounds(L.featureGroup(talhoes.map((t) => L.geoJSON(t.geometry))).getBounds(), { padding: [40, 40] });
      enquadrou.current = true;
    } else if (centro) {
      m.setView(paraLatLng(centro), 12);
      enquadrou.current = true;
    }
  }, [talhoes, centro]);

  // Talhões gravados
  useEffect(() => {
    const m = mapa.current;
    if (!m) return;
    const grupo = L.layerGroup().addTo(m);
    for (const t of talhoes) {
      const ativo = t.id === selecionado;
      if (ativo && modo === "editar") continue; // no lugar dele aparece o rascunho
      L.geoJSON(t.geometry, {
        interactive: modo === "ver",
        style: { color: ativo ? DESTAQUE : "#fff", weight: ativo ? 4 : 2.5, fillColor: ativo ? DESTAQUE : "#fff", fillOpacity: ativo ? 0.2 : 0.08 },
      })
        .bindTooltip(t.name, { permanent: true, direction: "center", className: "rotulo-talhao" })
        .on("click", () => atual.current.aoSelecionar(t.id))
        .addTo(grupo);
    }
    return () => {
      grupo.remove();
    };
  }, [talhoes, selecionado, modo]);

  useEffect(() => {
    const t = talhoes.find((t) => t.id === selecionado);
    if (t) mapa.current?.flyToBounds(L.geoJSON(t.geometry).getBounds(), { padding: [60, 60], maxZoom: 16, duration: 0.6 });
    // só quando a escolha muda, não a cada recarga da lista
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selecionado]);

  // Rascunho: contorno, cantos arrastáveis e pontos do meio, que criam um canto novo
  const grupoRascunho = useRef<L.LayerGroup | null>(null);
  useEffect(() => {
    const m = mapa.current;
    if (!m || arrastando.current) return; // refazer agora soltaria o canto da mão
    grupoRascunho.current?.remove();
    if (modo === "ver") return;
    const grupo = L.layerGroup().addTo(m);
    grupoRascunho.current = grupo;

    const contorno = L.polygon(cantos.map(paraLatLng), {
      color: DESTAQUE,
      weight: 4,
      fillColor: DESTAQUE,
      fillOpacity: 0.2,
      interactive: false,
    }).addTo(grupo);

    const arrastavel = (marcador: L.Marker, comPonto: (p: Ponto) => Ponto[]) =>
      marcador
        .on("dragstart", () => {
          arrastando.current = true;
        })
        .on("drag", () => {
          const { lng, lat } = marcador.getLatLng();
          const novos = comPonto([lng, lat]);
          contorno.setLatLngs(novos.map(paraLatLng));
          atual.current.aoMudarCantos(novos);
        })
        .on("dragend", () => {
          arrastando.current = false;
          const { lng, lat } = marcador.getLatLng();
          atual.current.aoMudarCantos(comPonto([lng, lat]));
        })
        .addTo(grupo);

    cantos.forEach((c, i) => {
      const marcador = L.marker(paraLatLng(c), { draggable: true, icon: icone("vertice", 18), title: "Arraste para mover. Toque para remover." });
      arrastavel(marcador, (p) => cantos.map((x, j) => (j === i ? p : x)));
      marcador.on("click", () => {
        if (modo === "desenhar" || cantos.length > 3) atual.current.aoMudarCantos(cantos.filter((_, j) => j !== i));
      });
    });

    if (cantos.length >= 3) {
      cantos.forEach((a, i) => {
        const b = cantos[(i + 1) % cantos.length];
        const meio = L.marker([(a[1] + b[1]) / 2, (a[0] + b[0]) / 2], {
          draggable: true,
          icon: icone("vertice-meio", 13),
          title: "Arraste para criar um canto",
          keyboard: false,
        });
        arrastavel(meio, (p) => [...cantos.slice(0, i + 1), p, ...cantos.slice(i + 1)]);
      });
    }
  }, [cantos, modo]);

  return (
    <div
      ref={caixa}
      className="isolate size-full"
      style={{ cursor: modo === "desenhar" ? "crosshair" : undefined }}
      role="application"
      aria-label="Mapa de satélite da fazenda"
    />
  );
}
