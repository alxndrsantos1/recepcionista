function responder(){

const mensagem =
document.getElementById("mensagem");

const chat =
document.getElementById("chat-box");

const texto = mensagem.value;

if(texto === "") return;

chat.innerHTML += `
<div class="user">
${texto}
</div>
`;

let resposta =
"Posso ajudar com agendamentos e atendimentos.";

if(texto.toLowerCase().includes("psicologo")){
resposta =
"Temos horários disponíveis amanhã às 14h e 16h.";
}

if(texto.toLowerCase().includes("consulta")){
resposta =
"Qual especialidade você deseja agendar?";
}

if(texto.toLowerCase().includes("delivery")){
resposta =
"Posso acompanhar seu pedido e informar o status da entrega.";
}

chat.innerHTML += `
<div class="ia">
${resposta}
</div>
`;

mensagem.value = "";

chat.scrollTop = chat.scrollHeight;
}

function darkMode(){
    document.body.classList.toggle("dark");
}