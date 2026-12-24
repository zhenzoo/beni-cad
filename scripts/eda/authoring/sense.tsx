export default () => (
  <board width="26mm" height="16mm" autorouter="local" minTraceWidth="0.22mm" pcbStyle={{silkscreenFontSize:1.1}}>
    <testpoint name="TP1" pcbX={-9} pcbY={4} schX={-5} schY={2.4} footprintVariant="pad" padDiameter={1} connections={{pin1:"net.CC1"}} />
    <testpoint name="TP2" pcbX={-3} pcbY={4} schX={-2} schY={2.4} footprintVariant="pad" padDiameter={1} connections={{pin1:"net.CC2"}} />
    <testpoint name="TP3" pcbX={5} pcbY={4} schX={2.5} schY={2.4} footprintVariant="pad" padDiameter={1} connections={{pin1:"net.VBUS"}} />
    <testpoint name="TP4" pcbX={0} pcbY={-5} schX={0} schY={-2.5} footprintVariant="pad" padDiameter={1} connections={{pin1:"net.GND"}} />
    <resistor name="R1" resistance="5.1k" footprint="0805" pcbX={-9} pcbY={0} pcbRotation={-90} schX={-5} schY={0} schRotation={-90} connections={{pin1:"net.CC1",pin2:"net.GND"}} />
    <resistor name="R2" resistance="5.1k" footprint="0805" pcbX={-3} pcbY={0} pcbRotation={-90} schX={-2} schY={0} schRotation={-90} connections={{pin1:"net.CC2",pin2:"net.GND"}} />
    <resistor name="R3" resistance="1000" footprint="1206" pcbX={3} pcbY={0} pcbRotation={-90} schX={1} schY={0} schRotation={-90} connections={{pin1:"net.VBUS",pin2:"net.GND"}} />
    <capacitor name="C1" capacitance="2.2uF" footprint="0805" pcbX={9} pcbY={0} pcbRotation={-90} schX={4} schY={0} schRotation={-90} connections={{pin1:"net.VBUS",pin2:"net.GND"}} />
  </board>
)
