export async function request(path, method = "GET", data = {}) {
  let response;

  try {
    response = await fetch("/api/" + path, {
      method,
      ...(method === "GET"
        ? {}
        : {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data)
          })
    });
  } catch {
    throw new Error("No hay conexión con la API local. Revisa que Flask esté ejecutándose.");
  }

  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("La API local no está disponible. Inicia Flask desde la terminal.");
  }

  const result = await response.json();

  if (!response.ok) {
    const error = new Error(result.error);
    error.status = response.status;
    throw error;
  }

  return result;
}

