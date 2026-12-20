import { trazo } from "./trazo";

describe("trazo", () => {
  it("va de izquierda a derecha y pone el máximo arriba", () => {
    expect(trazo([0, 10])).toBe("M0.0 44.0 L200.0 6.0");
  });

  it("no dibuja nada sin datos y aguanta series planas", () => {
    expect(trazo([])).toBe("");
    expect(trazo([5, 5, 5])).toBe("M0.0 44.0 L100.0 44.0 L200.0 44.0");
  });
});
