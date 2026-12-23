insert into public.exercises (
  id, slug, name, description, difficulty, muscle_groups, equipment, contraindications
)
values
  (
    '10000000-0000-4000-8000-000000000001',
    'wall-push-up',
    'Отжимания от стены',
    'Мягкое отжимание от стены с контролируемой амплитудой.',
    'beginner',
    array['chest', 'arms'],
    array['bodyweight'],
    array['shoulder', 'wrist']
  ),
  (
    '10000000-0000-4000-8000-000000000002',
    'glute-bridge',
    'Ягодичный мост',
    'Подъём таза лёжа без дополнительного веса.',
    'beginner',
    array['glutes', 'core'],
    array['bodyweight'],
    array['back']
  ),
  (
    '10000000-0000-4000-8000-000000000003',
    'bird-dog',
    'Разноимённое разгибание руки и ноги на четвереньках',
    'Из положения на четвереньках вытягивай противоположные руку и ногу. Удерживай корпус и таз ровно, затем поменяй сторону.',
    'beginner',
    array['core', 'back'],
    array['bodyweight'],
    array['back', 'wrist']
  ),
  (
    '10000000-0000-4000-8000-000000000004',
    'dead-bug',
    'Мёртвый жук',
    'Лёжа на спине, поочерёдно выпрямляй противоположные руку и ногу. Сохраняй поясницу и корпус устойчивыми.',
    'beginner',
    array['core'],
    array['bodyweight'],
    array['back']
  ),
  (
    '10000000-0000-4000-8000-000000000005',
    'chair-sit-to-stand',
    'Вставание со стула',
    'Медленное вставание со стула с устойчивой опорой.',
    'beginner',
    array['legs', 'glutes'],
    array['bodyweight'],
    array['knee', 'ankle']
  ),
  (
    '10000000-0000-4000-8000-000000000006',
    'calf-raise',
    'Подъём на носки',
    'Небольшой подъём на носки рядом с устойчивой опорой.',
    'beginner',
    array['calves'],
    array['bodyweight'],
    array['ankle']
  ),
  (
    '10000000-0000-4000-8000-000000000007',
    'march-in-place',
    'Шаги на месте',
    'Спокойный марш на месте с невысоким подъёмом коленей.',
    'beginner',
    array['legs', 'cardio'],
    array['bodyweight'],
    array['knee', 'ankle']
  ),
  (
    '10000000-0000-4000-8000-000000000008',
    'hip-hinge-wall',
    'Наклон таза назад',
    'Слегка согни колени и отведи таз назад к стене, сохраняя спину нейтральной. Вернись в стойку плавно.',
    'beginner',
    array['glutes', 'hamstrings'],
    array['bodyweight'],
    array['back']
  ),
  (
    '10000000-0000-4000-8000-000000000009',
    'wall-slide',
    'Скольжение руками по стене',
    'Прижми предплечья к стене и медленно скользи ими вверх в комфортной амплитуде, не поднимая плечи к ушам.',
    'beginner',
    array['shoulders', 'upper_back'],
    array['bodyweight'],
    array['shoulder']
  ),
  (
    '10000000-0000-4000-8000-000000000010',
    'wall-hip-hinge',
    'Наклон корпуса у стены',
    'Небольшой контролируемый наклон корпуса с опорой на стену.',
    'beginner',
    array['hamstrings', 'glutes'],
    array['bodyweight'],
    array[]::text[]
  ),
  (
    '10000000-0000-4000-8000-000000000011',
    'side-lying-leg-raise',
    'Разведение ног лёжа на боку',
    'Небольшой контролируемый подъём ноги лёжа на боку.',
    'beginner',
    array['hips', 'glutes'],
    array['bodyweight'],
    array['back']
  ),
  (
    '10000000-0000-4000-8000-000000000012',
    'prone-arm-lift',
    'Подъём рук лёжа на животе',
    'Небольшое поднятие рук лёжа на животе без веса.',
    'beginner',
    array['upper_back', 'shoulders'],
    array['bodyweight'],
    array['shoulder']
  ),
  (
    '10000000-0000-4000-8000-000000000013',
    'leg-press-machine',
    'Жим ногами в тренажёре',
    'Плавно выжимай платформу ногами и возвращай её, не блокируя колени.',
    'beginner',
    array['legs', 'glutes'],
    array['gym'],
    array['knee', 'ankle']
  ),
  (
    '10000000-0000-4000-8000-000000000014',
    'seated-chest-press',
    'Жим от груди в тренажёре',
    'Сидя на устойчивой опоре, плавно выжимай рукояти вперёд и возвращай их.',
    'beginner',
    array['chest', 'arms'],
    array['gym'],
    array['shoulder', 'wrist']
  ),
  (
    '10000000-0000-4000-8000-000000000015',
    'lat-pulldown',
    'Тяга верхнего блока к груди',
    'Плавно тяни рукоять к верхней части груди, сохраняя корпус устойчивым.',
    'beginner',
    array['back', 'upper_back', 'arms'],
    array['gym'],
    array['shoulder']
  ),
  (
    '10000000-0000-4000-8000-000000000016',
    'seated-cable-row',
    'Горизонтальная тяга блока',
    'Сиди устойчиво, тяни рукоять к корпусу и медленно возвращай её.',
    'beginner',
    array['upper_back', 'back', 'arms'],
    array['gym'],
    array['back', 'shoulder']
  ),
  (
    '10000000-0000-4000-8000-000000000017',
    'dumbbell-romanian-deadlift',
    'Румынская тяга с гантелями',
    'Отводи таз назад с лёгким сгибанием коленей и держи гантели близко к ногам.',
    'beginner',
    array['hamstrings', 'glutes'],
    array['gym'],
    array['back']
  ),
  (
    '10000000-0000-4000-8000-000000000018',
    'seated-leg-curl',
    'Сгибание ног в тренажёре',
    'Плавно сгибай ноги против сопротивления тренажёра и контролируй возврат.',
    'beginner',
    array['hamstrings', 'calves'],
    array['gym'],
    array['knee']
  ),
  (
    '10000000-0000-4000-8000-000000000019',
    'machine-shoulder-press',
    'Жим вверх в тренажёре',
    'Сохраняя спину на опоре, плавно выжимай рукояти вверх без рывка.',
    'beginner',
    array['shoulders', 'arms'],
    array['gym'],
    array['shoulder', 'wrist']
  ),
  (
    '10000000-0000-4000-8000-000000000020',
    'cable-glute-kickback',
    'Отведение ноги назад в кроссовере',
    'Держась за опору, плавно отводи ногу назад в небольшой комфортной амплитуде.',
    'beginner',
    array['glutes', 'hips'],
    array['gym'],
    array['back', 'knee']
  ),
  (
    '10000000-0000-4000-8000-000000000021',
    'dumbbell-bench-press',
    'Жим гантелей лёжа',
    'Лёжа на скамье, опускай гантели к груди под контролем и плавно выжимай вверх.',
    'beginner',
    array['chest', 'arms'],
    array['gym'],
    array['shoulder', 'wrist']
  ),
  (
    '10000000-0000-4000-8000-000000000022',
    'stationary-bike',
    'Велотренажёр в спокойном темпе',
    'Крути педали в ровном комфортном темпе, сохраняя устойчивое положение.',
    'beginner',
    array['cardio', 'legs'],
    array['gym'],
    array['knee', 'ankle']
  ),
  (
    '10000000-0000-4000-8000-000000000023',
    'cable-face-pull',
    'Тяга каната к лицу',
    'Плавно тяни канат к лицу, разводя руки и сохраняя корпус неподвижным.',
    'beginner',
    array['shoulders', 'upper_back'],
    array['gym'],
    array['shoulder']
  ),
  (
    '10000000-0000-4000-8000-000000000024',
    'cable-pallof-press',
    'Жим резинки перед собой с сопротивлением вращению корпуса',
    'Встань боком к закреплённой резинке, выжми её от груди и удерживай корпус прямо, не поворачиваясь.',
    'beginner',
    array['core'],
    array['gym'],
    array['back', 'shoulder']
  )
on conflict (id) do update set
  slug = excluded.slug,
  name = excluded.name,
  description = excluded.description,
  difficulty = excluded.difficulty,
  muscle_groups = excluded.muscle_groups,
  equipment = excluded.equipment,
  contraindications = excluded.contraindications;
