const xlsx = require("xlsx");
const fs = require("fs");
const path = require("path");

// Layouts
const person_table = (data) => {
  const id_person = data["CLAVE ALUMNO"].replace(/^0+/, "");
  const nombres = data["NOMBRE"].trim().split(" ");
  const name_i = nombres[0];
  const name_s = nombres[1] || "";
  const last_name_p = data["APELLIDO PATERNO"];
  const last_name_m = data["APELLIDO MATERNO"];

  return `
INSERT IGNORE INTO u_dl_a.person (id_person, name_i, name_s, last_name_p, last_name_m)
VALUES ('${id_person}', '${name_i}', '${name_s}', '${last_name_p}', '${last_name_m}');
`;
};

const student_table = (data) => {
  const username = data["CLAVE ALUMNO"].replace(/^0+/, "");
  const major_key = data["CARRERA"].split(" - ")[0];
  const major_specific_key = data["ESPECIALIDAD"];

  return `
INSERT IGNORE INTO u_dl_a.student (username, major_key, major_specific_key)
VALUES ('${username}', '${major_key}', '${major_specific_key}');
`;
};

const user_t_course_table = (data) => {
  const username = data["Clave del Alumno"].replace(/^0+/, "");
  const course_key = data["Clave Materia"];
  const section = data["Sección"];
  const semester = "2025_01_pr";

  return `
INSERT IGNORE INTO u_dl_a.user_t_course (course_key, section, semester, username)
VALUES ('${course_key}', '${section}', '${semester}', '${username}');
`;
};

const auser_table = (data) => {
  const username = data["Clave del Alumno"].replace(/^0+/, "");
  const password = "****";

  return `
INSERT IGNORE INTO u_dl_a.auser (username, id_person, password)
VALUES ('${username}', '${username}', '${password}');
`;
};

const honor_program_table = (data) => {
  const id_student = data["CLAVE ALUMNO"].replace(/^0+/, "");
  const id_major = data["CARRERA"].split(" - ")[0];
  const semester = "primavera";
  const year = "2025";

  return `
INSERT IGNORE INTO dthesis.honor_program (id_student, id_major, semester, year)
VALUES ('${id_student}', '${id_major.toLowerCase()}', '${semester}', '${year}');
`;
};

const student_major_table = (data) => {
  const id_student = data["CLAVE ALUMNO"].replace(/^0+/, "");
  const id_major = data["CARRERA"].split(" - ")[0];

  return `
INSERT IGNORE INTO dthesis.student_major (id_student, id_major)
VALUES ('${id_student}', '${id_major.toLowerCase()}');
`;
};

// Crear scripts SQL finales
function scripts(data) {
  let contenido = "";

  data.forEach((student) => {
    contenido += person_table(student.datos[1]) + "\n";
    contenido += student_table(student.datos[1]) + "\n";
    contenido += user_t_course_table(student.datos[0]) + "\n";
    contenido += auser_table(student.datos[0]) + "\n";

    if (student.datos[0].Carrera === "PROGRAMA DE HONORES") {
      contenido += honor_program_table(student.datos[1]) + "\n";
      contenido += student_major_table(student.datos[1]) + "\n";
    }

    contenido += "-- -----------------------------\n";
  });

  fs.writeFileSync("script_final.sql", contenido, "utf-8");
  console.log(
    `✅ Script generado correctamente como script_final.sql (${data.length} alumnos procesados)`
  );
}

// Leer archivo MAIN y evitar duplicados
const mainWorkbook = xlsx.readFile("MAIN.xlsx");
const mainSheet = mainWorkbook.Sheets[mainWorkbook.SheetNames[0]];
const mainData = xlsx.utils.sheet_to_json(mainSheet);

const seen = new Set();
let duplicados = 0;

const mainMap = mainData.reduce((acc, row) => {
  const id = String(row["Clave del Alumno"]).replace(/^0+/, "");
  if (id && !seen.has(id)) {
    seen.add(id);
    acc[id] = row;
  } else if (id) {
    duplicados++;
  }
  return acc;
}, {});

console.log(`🧹 Se ignoraron ${duplicados} duplicados en MAIN.xlsx`);

const mainIds = Object.keys(mainMap);

// Leer archivos en la carpeta 'escuelas'
const carpetaEscuelas = path.join(__dirname, "escuelas");
const archivos = fs
  .readdirSync(carpetaEscuelas)
  .filter((f) => f.endsWith(".xlsx"));

const coincidencias = [];

archivos.forEach((nombreArchivo) => {
  const ruta = path.join(carpetaEscuelas, nombreArchivo);
  const wb = xlsx.readFile(ruta);
  const sheet = wb.Sheets[wb.SheetNames[0]];
  const data = xlsx.utils.sheet_to_json(sheet, { range: 1 });

  data.forEach((fila) => {
    const idCrudo =
      fila["CLAVE ALUMNO"] || fila["Clave del Alumno"] || fila["clave alumno"];
    const id = idCrudo ? String(idCrudo).replace(/^0+/, "") : null;

    if (id && mainIds.includes(id)) {
      const delMain = mainMap[id];
      const delArchivo = fila;

      coincidencias.push({
        nombre_del_archivo: nombreArchivo,
        datos: [
          { fuente: "MAIN", ...delMain },
          { fuente: nombreArchivo, ...delArchivo },
        ],
      });
    }
  });
});

fs.writeFileSync(
  "coincidencias.json",
  JSON.stringify(coincidencias, null, 2),
  "utf-8"
);
console.log(
  `✅ Coincidencias guardadas en coincidencias.json (${coincidencias.length} resultados)`
);

console.log("Creando scripts sql...");
scripts(coincidencias);
