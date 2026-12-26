# Radar de voos: instalação (cerca de 20 minutos, sem custos)

1. Cria conta em serpapi.com (plano gratuito) e copia a tua API key
2. Instala a app **ntfy** no iPhone e subscreve um tópico com um nome longo e difícil de adivinhar
3. Cria conta em github.com e um repositório novo, público, chamado `radar-voos`
4. Em **Add file → Upload files**, carrega o `voos.py`
5. Em **Add file → Create new file**, escreve o nome `.github/workflows/voos.yml` e cola o conteúdo do `voos.yml`
6. Em **Settings → Secrets and variables → Actions**, cria dois secrets
   - `SERPAPI_KEY`: a tua chave
   - `NTFY_TOPIC`: o nome do tópico
7. Em **Actions → Radar de voos**, carrega em **Run workflow**
8. Depois de correr, vai a **Settings → Pages**, escolhe **Deploy from a branch**, ramo `main`, pasta `/docs`
9. Abre o endereço indicado no Safari e usa **Partilhar → Adicionar ao ecrã principal**

## A saber

- Gasta 7 pesquisas por dia, cerca de 217 por mês, dentro das 250 gratuitas
- Nos primeiros 7 dias os achados dependem só dos preços máximos, depois passam a comparar também com o histórico
- A pesquisa cobre os próximos 6 meses
- O repositório é público: o código e os preços ficam visíveis, as chaves não
- Nunca escrevas a chave dentro do código
- O preço pode não incluir bagagem e pode já ter mudado quando abrires
- Se o GitHub desativar a tarefa por inatividade, reativa-a em **Actions**
